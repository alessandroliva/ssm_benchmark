#Due to changes in the SSM PDF format, this parser is no longer used for 2025+ PDFs
import re
import pdfplumber
from pathlib import Path
from typing import List, Optional, Tuple
from schemas import QuestionExample

def parse_ssm_pdf_legacy(
    pdf_path: Path, 
    year: int, 
    image_dir: Optional[Path] = None
) -> Tuple[List[QuestionExample], str]:
    """
    Parses legacy SSM PDFs (2020-2024) where:
    - Checkboxes are images (not Unicode characters)
    - The correct answer is always A (stated in document header)
    - Options are plain: A: text, B: text, etc.
    """
    parsed_questions = []
    source_pdf = pdf_path.name
    
    with pdfplumber.open(pdf_path) as pdf:
        all_elements = []
        full_debug_text = []
        
        # Track image positions to detect repeated logos across pages
        # Format: (x0, y0_relative, width, height) -> count
        image_position_counts = {}
        HEADER_FOOTER_THRESHOLD = 0.12  # Top/bottom 12% of page is header/footer
        
        # 1. Collect all words and images with global Y coordinates
        current_y_offset = 0
        for page_num, page in enumerate(pdf.pages):
            words = page.extract_words()
            for word in words:
                word['page'] = page_num
                word['top'] += current_y_offset
                word['bottom'] += current_y_offset
                all_elements.append({'type': 'text', 'data': word})
            
            # Skip checkbox images or SSM logos
            page_height = float(page.height)
            for img_index, img in enumerate(page.images):
                img_width = img['x1'] - img['x0']
                img_height = img['bottom'] - img['top']
                
                # small squares (roughly 10-20pt)
                if img_width > 50 and img_height > 50:
                    # Check if image is in header/footer region
                    img_top_relative = img['top'] / page_height
                    img_bottom_relative = img['bottom'] / page_height
                    
                    in_header = img_top_relative < HEADER_FOOTER_THRESHOLD
                    in_footer = img_bottom_relative > (1 - HEADER_FOOTER_THRESHOLD)
                    
                    # Check if image is in a corner (likely logo position)
                    # Logos are often in top-left, top-right, bottom-left, or bottom-right corners
                    page_width = float(page.width)
                    left_margin = img['x0'] / page_width
                    right_margin = (page_width - img['x1']) / page_width
                    # If image is within 15% of left or right edge, it's in a corner
                    in_corner = left_margin < 0.15 or right_margin < 0.15
                    
                    # Track image position for detecting repeated logos
                    # Use relative position within page to account for page variations
                    position_key = (
                        round(img['x0'] / 10) * 10,  # Round to nearest 10pt for tolerance
                        round(img['top'] / 10) * 10,
                        round(img_width / 10) * 10,
                        round(img_height / 10) * 10
                    )
                    image_position_counts[position_key] = image_position_counts.get(position_key, 0) + 1
                    
                    # Skip images that are:
                    # 1. In header/footer AND in a corner (likely logos)
                    # 2. Repeated at the same position across many pages (likely logos)
                    is_likely_logo = (in_header and in_corner) or \
                                    (image_position_counts[position_key] > 3) or \
                                    (in_footer and in_corner)
                    
                    if not is_likely_logo:
                        img_data = {
                            'page': page_num,
                            'top': img['top'] + current_y_offset,
                            'bottom': img['bottom'] + current_y_offset,
                            'x0': img['x0'],
                            'x1': img['x1'],
                            'obj': img
                        }
                        all_elements.append({'type': 'image', 'data': img_data})
            
            current_y_offset += page_height

        # 2. Sort by vertical position
        all_elements.sort(key=lambda x: (x['data']['top'], x['data'].get('x0', 0)))

        # 3. Process into lines
        processed_elements = []
        if not all_elements:
            return [], ""

        current_line_elements = [all_elements[0]]
        for el in all_elements[1:]:
            if el['type'] == 'text' and current_line_elements[-1]['type'] == 'text' and \
               abs(el['data']['top'] - current_line_elements[-1]['data']['top']) < 3:
                current_line_elements.append(el)
            else:
                if current_line_elements[0]['type'] == 'image':
                    processed_elements.append(current_line_elements[0])
                    full_debug_text.append("[IMAGE]")
                else:
                    current_line_elements.sort(key=lambda x: x['data']['x0'])
                    line_text = " ".join([w['data']['text'] for w in current_line_elements])
                    processed_elements.append({
                        'type': 'text', 
                        'text': line_text, 
                        'top': current_line_elements[0]['data']['top'],
                        'page': current_line_elements[0]['data']['page']
                    })
                    full_debug_text.append(line_text)
                current_line_elements = [el]
        
        if current_line_elements:
            if current_line_elements[0]['type'] == 'image':
                processed_elements.append(current_line_elements[0])
                full_debug_text.append("[IMAGE]")
            else:
                line_text = " ".join([w['data']['text'] for w in current_line_elements])
                processed_elements.append({'type': 'text', 'text': line_text, 'top': current_line_elements[0]['data']['top'], 'page': current_line_elements[0]['data']['page']})
                full_debug_text.append(line_text)

        debug_str = "\n".join(full_debug_text)

        # 4. Group by questions titled "Domanda"
        question_groups = []
        current_group = []
        for el in processed_elements:
            if el['type'] == 'text' and re.search(r"Domanda\s+\d+:", el['text']):
                if current_group:
                    question_groups.append(current_group)
                current_group = [el]
            elif current_group:
                current_group.append(el)
        if current_group:
            question_groups.append(current_group)

        # 5. Parse each group
        for group in question_groups:
            try:
                header_text = group[0]['text']
                header_match = re.search(r"Domanda\s+(\d+):\s*\(codice domanda:\s*([\w\d]+)\)", header_text)
                if not header_match:
                    continue
                
                q_num = int(header_match.group(1))
                q_id = header_match.group(2)
                
                stem_parts = []
                options_raw = {}
                question_images = []
                current_option_letter = None
                question_image_counter = 0
                
                for el in group[1:]:
                    if el['type'] == 'image':
                        # Only save real content images, not checkbox graphics
                        if image_dir:
                            img_path = save_legacy_image(pdf, el['data'], q_id, question_image_counter, image_dir)
                            if img_path:
                                question_images.append(img_path)
                                question_image_counter += 1
                        continue
                    
                    text = el['text'].strip()
                    if not text:
                        continue

                    # Check for option pattern: A: text, B: text, etc.
                    # In legacy format, options don't have checkbox characters
                    option_match = re.match(r"^([A-E]):\s*(.*)", text)
                    
                    if option_match:
                        letter, content = option_match.groups()
                        options_raw[letter] = content.strip()
                        current_option_letter = letter
                    elif current_option_letter:
                        # Continue existing option
                        options_raw[current_option_letter] += " " + text
                    else:
                        # Part of stem
                        stem_parts.append(text)

                stem = " ".join(stem_parts).strip()
                stem = re.sub(r'\s+', ' ', stem)
                
                # In legacy format, the answer is ALWAYS A (stated in document header)
                if len(options_raw) == 5:
                    parsed_questions.append(QuestionExample(
                        id=q_id,
                        year=year,
                        source_pdf=source_pdf,
                        question_number=q_num,
                        prompt=stem,
                        choices=options_raw,
                        answer="A",  # Always A in legacy format
                        images=question_images
                    ))
                else:
                    print(f"Skipped Q{q_num} ({q_id}): found {len(options_raw)} options")
            except Exception as e:
                print(f"Error parsing Q: {e}")
                continue
                
    return parsed_questions, debug_str

def save_legacy_image(pdf, img_info, q_id, img_index: int, image_dir: Path) -> Optional[str]:
    """Extracts a content image and saves it."""
    try:
        page = pdf.pages[img_info['page']]
        bbox = (img_info['x0'], img_info['top'] % page.height, img_info['x1'], img_info['bottom'] % page.height)
        
        image_dir.mkdir(parents=True, exist_ok=True)
        img_filename = f"{q_id}.png" if img_index == 0 else f"{q_id}_{img_index}.png"
        img_path = image_dir / img_filename
        
        cropped = page.crop(bbox)
        img = cropped.to_image(resolution=300)
        img.save(str(img_path))
        
        return f"images/{pdf.stream.name.split('/')[-1].replace('.pdf', '')}/{img_filename}"
    except Exception as e:
        print(f"Failed to save image {q_id}: {e}")
        return None

