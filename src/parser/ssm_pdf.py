import re
import pdfplumber
from pathlib import Path
from typing import List, Dict, Any, Optional
from schemas import QuestionExample

def parse_ssm_pdf(
    pdf_path: Path, 
    year: int, 
    image_dir: Optional[Path] = None
) -> tuple[List[QuestionExample], str]:
    """
    Parses an SSM PDF using pdfplumber to handle text and images spatially.
    """
    parsed_questions = []
    source_pdf = pdf_path.name
    MARKERS = "☑☒☐"
    
    with pdfplumber.open(pdf_path) as pdf:
        all_elements = []
        full_debug_text = []
        
        # 1. Collect all words and images with global Y coordinates
        current_y_offset = 0
        for page_num, page in enumerate(pdf.pages):
            # Words
            words = page.extract_words()
            for word in words:
                word['page'] = page_num
                word['top'] += current_y_offset
                word['bottom'] += current_y_offset
                all_elements.append({'type': 'text', 'data': word})
            
            # Images
            for img_index, img in enumerate(page.images):
                img_data = {
                    'page': page_num,
                    'top': img['top'] + current_y_offset,
                    'bottom': img['bottom'] + current_y_offset,
                    'x0': img['x0'],
                    'x1': img['x1'],
                    'index': img_index,
                    'obj': img
                }
                all_elements.append({'type': 'image', 'data': img_data})
            
            current_y_offset += float(page.height)

        # 2. Sort all elements by vertical position
        all_elements.sort(key=lambda x: (x['data']['top'], x['data'].get('x0', 0)))

        # 3. Process into lines
        processed_elements = []
        if not all_elements:
            return [], ""

        current_line_elements = [all_elements[0]]
        for el in all_elements[1:]:
            # Group text words on the same line (allowing 3pt variance)
            if el['type'] == 'text' and current_line_elements[-1]['type'] == 'text' and \
               abs(el['data']['top'] - current_line_elements[-1]['data']['top']) < 3:
                current_line_elements.append(el)
            else:
                # Process the previous line
                if current_line_elements[0]['type'] == 'image':
                    processed_elements.append(current_line_elements[0])
                    full_debug_text.append("[IMAGE]")
                else:
                    # Sort words in line by X position
                    current_line_elements.sort(key=lambda x: x['data']['x0'])
                    words = [w['data']['text'] for w in current_line_elements]
                    
                    # Normalize: move any checkbox marker to the front
                    # This fixes PDF extraction quirks where the marker ends up misplaced
                    marker_indices = [i for i, w in enumerate(words) if w in "☑☒☐"]
                    if marker_indices:
                        marker = words.pop(marker_indices[0])
                        words.insert(0, marker)
                    
                    line_text = " ".join(words)
                    processed_elements.append({
                        'type': 'text', 
                        'text': line_text, 
                        'top': current_line_elements[0]['data']['top'],
                        'page': current_line_elements[0]['data']['page']
                    })
                    full_debug_text.append(line_text)
                current_line_elements = [el]
        
        # Add the last line
        if current_line_elements:
            if current_line_elements[0]['type'] == 'image':
                processed_elements.append(current_line_elements[0])
                full_debug_text.append("[IMAGE]")
            else:
                current_line_elements.sort(key=lambda x: x['data']['x0'])
                words = [w['data']['text'] for w in current_line_elements]
                
                # Normalize: move any checkbox marker to the front
                marker_indices = [i for i, w in enumerate(words) if w in "☑☒☐"]
                if marker_indices:
                    marker = words.pop(marker_indices[0])
                    words.insert(0, marker)
                
                line_text = " ".join(words)
                processed_elements.append({'type': 'text', 'text': line_text, 'top': current_line_elements[0]['data']['top'], 'page': current_line_elements[0]['data']['page']})
                full_debug_text.append(line_text)

        debug_str = "\n".join(full_debug_text)

        # 4. Group by "Domanda"
        question_groups = []
        current_group = []
        for el in processed_elements:
            # Use search instead of match to handle potential leading artifacts
            if el['type'] == 'text' and re.search(r"Domanda\s+\d+:", el['text']):
                if current_group:
                    question_groups.append(current_group)
                current_group = [el]
            elif current_group:
                current_group.append(el)
        if current_group:
            question_groups.append(current_group)

        # 5. Parse each group into QuestionExample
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
                answer_letter = None
                question_images = []
                current_option_letter = None
                question_image_counter = 0
                
                for el in group[1:]:
                    if el['type'] == 'image':
                        if image_dir:
                            img_path = save_pdf_image(pdf, el['data'], q_id, question_image_counter, image_dir)
                            if img_path:
                                question_images.append(img_path)
                                question_image_counter += 1
                        continue
                    
                    text = el['text'].strip()
                    if not text:
                        continue

                    # Try multiple option patterns:
                    # Pattern 1: marker at start - "☒ A: content"
                    # Pattern 2: marker at end - "A: content ☐"
                    # Pattern 3: just letter - "A: content" (marker might be on continuation line)
                    
                    option_match_start = re.search(rf"^([{MARKERS}])\s*([A-E]):\s*(.*)", text)
                    option_match_end = re.search(rf"^([A-E]):\s*(.*?)\s*([{MARKERS}])\s*$", text)
                    option_match_plain = re.search(rf"^([A-E]):\s*(.*)", text)
                    
                    if option_match_start:
                        marker, letter, content = option_match_start.groups()
                        options_raw[letter] = content.strip()
                        current_option_letter = letter
                        if marker in "☑☒":
                            answer_letter = letter
                    elif option_match_end:
                        letter, content, marker = option_match_end.groups()
                        options_raw[letter] = content.strip()
                        current_option_letter = letter
                        if marker in "☑☒":
                            answer_letter = letter
                    elif option_match_plain and not current_option_letter:
                        # Plain option without visible marker (marker might come later)
                        letter, content = option_match_plain.groups()
                        # Check if there's a marker anywhere in the content
                        marker_in_content = re.search(rf"([{MARKERS}])", content)
                        if marker_in_content:
                            marker = marker_in_content.group(1)
                            content = content.replace(marker, "").strip()
                            if marker in "☑☒":
                                answer_letter = letter
                        options_raw[letter] = content.strip()
                        current_option_letter = letter
                    elif current_option_letter:
                        # Append to current option, but check for trailing marker
                        marker_match = re.search(rf"([{MARKERS}])", text)
                        if marker_match:
                            marker = marker_match.group(1)
                            if marker in "☑☒":
                                answer_letter = current_option_letter
                            text = text.replace(marker, "").strip()
                        options_raw[current_option_letter] += " " + text
                    else:
                        # Append to stem
                        stem_parts.append(text)

                # Finalize stem
                stem = " ".join(stem_parts).strip()
                stem = re.sub(r'\s+', ' ', stem)
                
                # Check if we have a valid question
                if len(options_raw) == 5 and answer_letter:
                    parsed_questions.append(QuestionExample(
                        id=q_id,
                        year=year,
                        source_pdf=source_pdf,
                        question_number=q_num,
                        prompt=stem,
                        choices=options_raw,
                        answer=answer_letter,
                        images=question_images
                    ))
                else:
                    # Log failure for debugging
                    print(f"Skipped Q{q_num} ({q_id}): found {len(options_raw)} options, answer={answer_letter}")
            except Exception as e:
                print(f"Error parsing Q: {e}")
                continue
                
    return parsed_questions, debug_str

def save_pdf_image(pdf, img_info, q_id, img_index: int, image_dir: Path) -> Optional[str]:
    """Extracts an image and saves it as {q_id}.png directly in image_dir."""
    try:
        page = pdf.pages[img_info['page']]
        bbox = (img_info['x0'], img_info['top'] % page.height, img_info['x1'], img_info['bottom'] % page.height)
        
        image_dir.mkdir(parents=True, exist_ok=True)
        # Use just q_id for first image, add suffix only if there are multiple
        img_filename = f"{q_id}.png" if img_index == 0 else f"{q_id}_{img_index}.png"
        img_path = image_dir / img_filename
        
        cropped = page.crop(bbox)
        img = cropped.to_image(resolution=300)
        img.save(str(img_path))
        
        # Return path relative to the images folder
        return f"images/{pdf.stream.name.split('/')[-1].replace('.pdf', '')}/{img_filename}"
    except Exception as e:
        print(f"Failed to save image {q_id}: {e}")
        return None
