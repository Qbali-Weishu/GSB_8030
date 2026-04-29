#!/usr/bin/env python3
import argparse
import os
import sys
from pathlib import Path

try:
    import qrcode
    from qrcode.constants import ERROR_CORRECT_L, ERROR_CORRECT_M, ERROR_CORRECT_Q, ERROR_CORRECT_H
except ImportError:
    print("Error: qrcode library not found. Install with 'pip install qrcode'")
    sys.exit(1)

try:
    from barcode import Code128, EAN13
    from barcode.writer import ImageWriter
except ImportError:
    print("Error: python-barcode library not found. Install with 'pip install python-barcode'")
    sys.exit(1)

try:
    from PIL import Image
except ImportError:
    print("Error: Pillow library not found. Install with 'pip install Pillow'")
    sys.exit(1)


def calculate_ean13_checkdigit(digits):
    if len(digits) != 12:
        raise ValueError("EAN-13 requires exactly 12 digits before check digit")
    
    if not digits.isdigit():
        raise ValueError("EAN-13 requires only digits")
    
    odd_sum = sum(int(digits[i]) for i in range(0, 12, 2))
    even_sum = sum(int(digits[i]) for i in range(1, 12, 2))
    total = odd_sum + even_sum * 3
    check_digit = (10 - (total % 10)) % 10
    return str(check_digit)


def get_error_correction_level(level):
    levels = {
        'L': ERROR_CORRECT_L,
        'M': ERROR_CORRECT_M,
        'Q': ERROR_CORRECT_Q,
        'H': ERROR_CORRECT_H
    }
    return levels.get(level.upper(), ERROR_CORRECT_M)


def is_valid_code128_char(c):
    code_point = ord(c)
    return 0 <= code_point <= 127


def get_invalid_code128_chars(data):
    invalid = []
    for c in data:
        if not is_valid_code128_char(c):
            if c not in invalid:
                invalid.append(c)
    return invalid


def has_chinese_chars(data):
    return any('\u4e00' <= c <= '\u9fff' for c in data)


def validate_content(content, barcode_type, auto_check=True):
    errors = []
    warnings = []
    corrected_content = None
    
    if barcode_type in ['qr', 'qrcode']:
        if not content:
            errors.append("Content cannot be empty")
    
    elif barcode_type == 'code128':
        if not content:
            errors.append("Content cannot be empty")
        invalid_chars = get_invalid_code128_chars(content)
        if invalid_chars:
            if has_chinese_chars(content):
                errors.append(
                    f"Code128不支持中文字符: {', '.join(repr(c) for c in invalid_chars[:10])}\n"
                    f"      提示: 如需生成包含中文的条码，请使用QR码 (--type qr)"
                )
            else:
                errors.append(
                    f"Code128不支持以下字符: {', '.join(repr(c) for c in invalid_chars[:10])}\n"
                    f"      提示: 如需生成包含特殊字符的条码，请使用QR码 (--type qr)"
                )
    
    elif barcode_type == 'ean13':
        if not content.isdigit():
            errors.append("EAN-13 requires only digits")
        elif auto_check:
            if len(content) == 12:
                pass
            elif len(content) == 13:
                provided_check = content[-1]
                calculated_check = calculate_ean13_checkdigit(content[:12])
                if provided_check != calculated_check:
                    corrected_content = content[:12] + calculated_check
                    warnings.append(
                        f"EAN-13校验位错误: 提供的校验位是 {provided_check}，正确的校验位是 {calculated_check}\n"
                        f"      已自动修正为: {corrected_content}"
                    )
            else:
                errors.append(f"EAN-13 requires 12 digits (auto check) or 13 digits, got {len(content)}")
        elif not auto_check:
            if len(content) != 13:
                errors.append(f"EAN-13 without auto-check requires exactly 13 digits, got {len(content)}")
    
    return errors, warnings, corrected_content


def validate_all_contents(contents, barcode_type, auto_check=True):
    valid_contents = []
    skipped_contents = []
    corrected_items = []
    
    for idx, content in enumerate(contents, 1):
        errors, warnings, corrected_content = validate_content(content, barcode_type, auto_check)
        
        if warnings:
            for warning in warnings:
                print(f"  [Warning] Item {idx}: {warning}")
            if corrected_content:
                corrected_items.append({
                    'index': idx,
                    'original': content,
                    'corrected': corrected_content
                })
                content = corrected_content
        
        if errors:
            error_msg = "; ".join(errors)
            print(f"  [Skipped] Item {idx}: '{content}' - {error_msg}")
            skipped_contents.append({
                'index': idx,
                'content': content,
                'reason': error_msg
            })
        else:
            valid_contents.append((idx, content))
    
    return valid_contents, skipped_contents, corrected_items


def generate_output_filename(data, index, barcode_type):
    safe_name = "".join(c if c.isalnum() or c in ('-', '_', '.', '~', '#', '@', '+') else '_' for c in str(data)[:60])
    if not safe_name:
        safe_name = f"item_{index}"
    return f"barcode_{barcode_type}_{index:03d}_{safe_name}"


def estimate_barcode_size(data, barcode_type, module_width, module_height):
    if barcode_type == 'code128':
        char_count = len(data)
        total_modules = char_count * 11 + 35
        estimated_width = total_modules * module_width
        estimated_height = module_height * 10
        return estimated_width, estimated_height
    
    elif barcode_type == 'ean13':
        total_modules = 113
        estimated_width = total_modules * module_width
        estimated_height = module_height * 10
        return estimated_width, estimated_height
    
    return None, None


def calculate_module_size(target_width, target_height, data, barcode_type, aspect_ratio=None):
    if barcode_type == 'code128':
        char_count = len(data)
        total_modules_width = char_count * 11 + 35
        total_modules_height = 10
    elif barcode_type == 'ean13':
        total_modules_width = 113
        total_modules_height = 10
    else:
        return 1.0, 5.0
    
    if aspect_ratio:
        target_ratio = aspect_ratio
        estimated_ratio = total_modules_width / total_modules_height
        ratio_factor = target_ratio / estimated_ratio
        module_width = 1.0 * ratio_factor
        module_height = 5.0
    elif target_width and target_height:
        module_width = target_width / total_modules_width
        module_height = target_height / total_modules_height
    elif target_width:
        module_width = target_width / total_modules_width
        module_height = 5.0
    elif target_height:
        module_height = target_height / total_modules_height
        module_width = 1.0
    else:
        module_width = 1.0
        module_height = 5.0
    
    return module_width, module_height


def calculate_qr_box_size(target_width, target_height, border=4):
    if target_width or target_height:
        base_box_size = 10
        estimated_base_width = (21 + 2 * border) * base_box_size
        
        if target_width:
            box_size = max(1, int(target_width / (21 + 2 * border)))
        elif target_height:
            box_size = max(1, int(target_height / (21 + 2 * border)))
        else:
            box_size = base_box_size
        
        return box_size
    return 10


def generate_qr_code(data, output_path, box_size=10, border=4, error_correction='M', 
                      format='PNG', target_width=None, target_height=None):
    error_level = get_error_correction_level(error_correction)
    
    if target_width or target_height:
        box_size = calculate_qr_box_size(target_width, target_height, border)
    
    qr = qrcode.QRCode(
        version=None,
        error_correction=error_level,
        box_size=box_size,
        border=border,
    )
    qr.add_data(data)
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="black", back_color="white")
    
    if format.upper() == 'JPG' or format.upper() == 'JPEG':
        img = img.convert('RGB')
    
    output_file = f"{output_path}.{format.lower()}"
    img.save(output_file, format.upper() if format.upper() != 'JPG' else 'JPEG')
    
    return output_file


def generate_code128(data, output_path, module_width=1, module_height=5, format='PNG',
                      target_width=None, target_height=None, aspect_ratio=None):
    if target_width or target_height or aspect_ratio:
        module_width, module_height = calculate_module_size(
            target_width, target_height, data, 'code128', aspect_ratio
        )
    
    code128_writer = ImageWriter()
    
    code = Code128(data, writer=code128_writer)
    
    temp_file = code.save(output_path, options={
        'module_width': module_width,
        'module_height': module_height,
        'write_text': False,
    })
    
    if os.path.exists(temp_file):
        final_file = f"{output_path}.{format.lower()}"
        if temp_file != final_file:
            img = Image.open(temp_file)
            if format.upper() == 'JPG' or format.upper() == 'JPEG':
                img = img.convert('RGB')
            img.save(final_file, format.upper() if format.upper() != 'JPG' else 'JPEG')
            os.remove(temp_file)
            return final_file, module_width, module_height
        return temp_file, module_width, module_height
    
    return temp_file, module_width, module_height


def generate_ean13(data, output_path, module_width=1, module_height=5, format='PNG',
                    auto_check=True, target_width=None, target_height=None, aspect_ratio=None):
    if auto_check and len(data) == 12:
        check_digit = calculate_ean13_checkdigit(data)
        full_code = data + check_digit
    elif len(data) == 13:
        full_code = data
    else:
        raise ValueError("EAN-13 requires 12 digits (without check) or 13 digits (with check)")
    
    if target_width or target_height or aspect_ratio:
        module_width, module_height = calculate_module_size(
            target_width, target_height, full_code, 'ean13', aspect_ratio
        )
    
    ean13_writer = ImageWriter()
    
    code = EAN13(full_code, writer=ean13_writer)
    
    temp_file = code.save(output_path, options={
        'module_width': module_width,
        'module_height': module_height,
        'write_text': False,
    })
    
    if os.path.exists(temp_file):
        final_file = f"{output_path}.{format.lower()}"
        if temp_file != final_file:
            img = Image.open(temp_file)
            if format.upper() == 'JPG' or format.upper() == 'JPEG':
                img = img.convert('RGB')
            img.save(final_file, format.upper() if format.upper() != 'JPG' else 'JPEG')
            os.remove(temp_file)
            return final_file, full_code, module_width, module_height
        return temp_file, full_code, module_width, module_height
    
    return temp_file, full_code, module_width, module_height


def read_contents_from_file(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        lines = f.read().splitlines()
    return [line.strip() for line in lines if line.strip()]


def main():
    parser = argparse.ArgumentParser(
        description='Batch generate barcode and QR code images',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Examples:
  # Generate QR code from string
  python barcode_generator.py --data "Hello World" --type qr -o output
  
  # Generate Code128 from file
  python barcode_generator.py --file contents.txt --type code128 -o output_dir
  
  # Generate EAN-13 with auto check digit
  python barcode_generator.py --data "123456789012" --type ean13 -o output
  
  # Generate QR code with high error correction
  python barcode_generator.py --data "Test" --type qr --error-correction H -o output
  
  # Custom module size (direct control)
  python barcode_generator.py --data "Test" --type code128 --module-width 2 --module-height 8 -o output
  
  # Control by total height (module height auto calculated)
  python barcode_generator.py --data "Test" --type code128 --total-height 100 -o output
  
  # Control by aspect ratio (width/height ratio)
  python barcode_generator.py --data "Test" --type code128 --aspect-ratio 2.5 -o output
  
  # Control by target width/height (without resizing)
  python barcode_generator.py --data "Test" --type qr --target-width 400 -o output
  
  # QR code with custom border
  python barcode_generator.py --data "Test" --type qr --box-size 8 --border 2 -o output

Important:
  - Code128/EAN-13 do NOT support Chinese characters. Use QR code for Chinese.
  - EAN-13 check digit will be automatically corrected if wrong.
        '''
    )
    
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument('--data', '-d', type=str, help='Direct data string to encode')
    input_group.add_argument('--file', '-f', type=str, help='Path to text file with one item per line')
    
    parser.add_argument('--type', '-t', type=str, required=True,
                       choices=['qr', 'qrcode', 'code128', 'ean13'],
                       help='Barcode type: qr/qrcode, code128, ean13')
    
    parser.add_argument('--output', '-o', type=str, default='.',
                       help='Output directory or file path (default: current directory)')
    
    parser.add_argument('--format', '-F', type=str, default='PNG',
                       choices=['PNG', 'JPG', 'JPEG', 'png', 'jpg', 'jpeg'],
                       help='Output image format (default: PNG)')
    
    qr_group = parser.add_argument_group('QR Code Options')
    qr_group.add_argument('--box-size', type=int, default=10,
                         help='QR code: size of each box/pixel (default: 10)')
    qr_group.add_argument('--border', type=int, default=4,
                         help='QR code: border width in boxes (default: 4, minimum 4)')
    qr_group.add_argument('--error-correction', '--ec', type=str, default='M',
                         choices=['L', 'M', 'Q', 'H', 'l', 'm', 'q', 'h'],
                         help='QR code error correction level: L (7%), M (15%), Q (25%), H (30%) (default: M)')
    
    barcode_group = parser.add_argument_group('Code128/EAN-13 Direct Module Control')
    barcode_group.add_argument('--module-width', '--mw', type=float, default=1.0,
                              help='Barcode: width of each module (default: 1.0)')
    barcode_group.add_argument('--module-height', '--mh', type=float, default=5.0,
                              help='Barcode: height of each module (default: 5.0)')
    barcode_group.add_argument('--no-auto-check', action='store_true',
                              help='EAN-13: do not auto-calculate check digit (use provided 13 digits)')
    
    size_group = parser.add_argument_group('Size Control (Alternative to Module Size)')
    size_group.add_argument('--target-width', '--tw', type=int, default=None,
                           help='Target image width in pixels (module size auto calculated)')
    size_group.add_argument('--target-height', '--th', type=int, default=None,
                           help='Target image height in pixels (module size auto calculated)')
    size_group.add_argument('--total-height', type=int, default=None,
                           help='Total image height in pixels (alias for --target-height)')
    size_group.add_argument('--aspect-ratio', '--ar', type=float, default=None,
                           help='Width/height ratio (e.g., 2.5 means width is 2.5x height)')
    
    args = parser.parse_args()
    
    if args.total_height:
        args.target_height = args.total_height
    
    if args.file:
        if not os.path.exists(args.file):
            print(f"Error: File not found: {args.file}")
            sys.exit(1)
        contents = read_contents_from_file(args.file)
        if not contents:
            print(f"Error: No valid contents found in {args.file}")
            sys.exit(1)
    else:
        contents = [args.data]
    
    barcode_type = args.type.lower()
    auto_check = not args.no_auto_check
    
    print(f"\n{'='*60}")
    print(f"Pre-validation for {barcode_type.upper()}...")
    print(f"{'='*60}")
    
    valid_contents, skipped_contents, corrected_items = validate_all_contents(
        contents, barcode_type, auto_check
    )
    
    if not valid_contents:
        print("\nError: No valid contents to process after validation.")
        if barcode_type in ['code128', 'ean13']:
            print(f"\n提示: {barcode_type.upper()} 不支持中文字符。")
            print(f"      如需生成包含中文的条码，请使用QR码:")
            print(f"      python barcode_generator.py --file {args.file if args.file else '<your_file>'} --type qr -o output_dir")
        sys.exit(1)
    
    print(f"\n{'='*60}")
    print(f"Processing {len(valid_contents)} valid items, {len(skipped_contents)} skipped")
    if corrected_items:
        print(f"  {len(corrected_items)} items were automatically corrected")
    print(f"{'='*60}\n")
    
    output_dir = args.output
    if len(valid_contents) > 1 or os.path.isdir(output_dir) or not output_dir:
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
    
    format_ext = args.format.upper()
    if format_ext == 'JPG':
        format_ext = 'JPEG'
    
    results = []
    
    for original_idx, content in valid_contents:
        try:
            if len(valid_contents) == 1 and not os.path.isdir(output_dir):
                base_filename = output_dir
            else:
                filename = generate_output_filename(content, original_idx, barcode_type)
                base_filename = os.path.join(output_dir, filename)
            
            if barcode_type in ['qr', 'qrcode']:
                output_file = generate_qr_code(
                    content, 
                    base_filename, 
                    box_size=args.box_size,
                    border=args.border,
                    error_correction=args.error_correction,
                    format=format_ext,
                    target_width=args.target_width,
                    target_height=args.target_height
                )
                results.append({
                    'index': original_idx,
                    'content': content,
                    'type': 'QR Code',
                    'output': output_file,
                    'status': 'success'
                })
                print(f"  [OK] QR Code: {content} -> {output_file}")
            
            elif barcode_type == 'code128':
                output_file, used_mw, used_mh = generate_code128(
                    content,
                    base_filename,
                    module_width=args.module_width,
                    module_height=args.module_height,
                    format=format_ext,
                    target_width=args.target_width,
                    target_height=args.target_height,
                    aspect_ratio=args.aspect_ratio
                )
                results.append({
                    'index': original_idx,
                    'content': content,
                    'type': 'Code128',
                    'output': output_file,
                    'module_width': used_mw,
                    'module_height': used_mh,
                    'status': 'success'
                })
                size_info = f" (mw={used_mw:.2f}, mh={used_mh:.2f})"
                print(f"  [OK] Code128: {content} -> {output_file}{size_info}")
            
            elif barcode_type == 'ean13':
                output_file, full_code, used_mw, used_mh = generate_ean13(
                    content,
                    base_filename,
                    module_width=args.module_width,
                    module_height=args.module_height,
                    format=format_ext,
                    auto_check=auto_check,
                    target_width=args.target_width,
                    target_height=args.target_height,
                    aspect_ratio=args.aspect_ratio
                )
                results.append({
                    'index': original_idx,
                    'content': content,
                    'full_code': full_code,
                    'type': 'EAN-13',
                    'output': output_file,
                    'module_width': used_mw,
                    'module_height': used_mh,
                    'status': 'success'
                })
                size_info = f" (mw={used_mw:.2f}, mh={used_mh:.2f})"
                if len(content) == 12:
                    print(f"  [OK] EAN-13: {content} -> {full_code} (check: {full_code[-1]}) -> {output_file}{size_info}")
                else:
                    print(f"  [OK] EAN-13: {content} -> {output_file}{size_info}")
        
        except Exception as e:
            results.append({
                'index': original_idx,
                'content': content,
                'type': barcode_type,
                'error': str(e),
                'status': 'failed'
            })
            print(f"  [FAILED] {content}: {e}")
    
    print("\n" + "="*60)
    success_count = sum(1 for r in results if r['status'] == 'success')
    fail_count = len(results) - success_count
    total_skipped = len(skipped_contents)
    total_corrected = len(corrected_items)
    
    print(f"Final Summary:")
    print(f"  Total items: {len(contents)}")
    print(f"  Valid (processed): {len(valid_contents)}")
    print(f"  Skipped (pre-validation): {total_skipped}")
    if total_corrected > 0:
        print(f"  Auto-corrected: {total_corrected}")
    print(f"  Successfully generated: {success_count}")
    print(f"  Failed during generation: {fail_count}")
    
    if corrected_items:
        print(f"\nAuto-corrected items (EAN-13 check digit):")
        for item in corrected_items:
            print(f"  [{item['index']}] Original: {item['original']} -> Corrected: {item['corrected']}")
    
    if skipped_contents:
        print(f"\nSkipped items:")
        for item in skipped_contents:
            print(f"  [{item['index']}] '{item['content']}'")
            print(f"      Reason: {item['reason']}")
    
    if fail_count > 0:
        print(f"\nFailed items:")
        for result in results:
            if result['status'] == 'failed':
                print(f"  [{result['index']}] '{result['content']}': {result['error']}")
    
    if success_count > 0:
        print(f"\nSuccessfully generated:")
        for result in results:
            if result['status'] == 'success':
                extra = f" (full: {result.get('full_code', '')})" if result['type'] == 'EAN-13' else ""
                size_info = ""
                if 'module_width' in result:
                    size_info = f" [mw={result['module_width']:.2f}, mh={result['module_height']:.2f}]"
                print(f"  [{result['index']}] {result['type']}: '{result['content']}'{extra} -> {result['output']}{size_info}")


if __name__ == '__main__':
    main()
