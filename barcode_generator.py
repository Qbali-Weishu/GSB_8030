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


def generate_qr_code(data, output_path, size=10, error_correction='M', format='PNG'):
    error_level = get_error_correction_level(error_correction)
    
    qr = qrcode.QRCode(
        version=None,
        error_correction=error_level,
        box_size=size,
        border=4,
    )
    qr.add_data(data)
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="black", back_color="white")
    
    if format.upper() == 'JPG' or format.upper() == 'JPEG':
        img = img.convert('RGB')
    
    output_file = f"{output_path}.{format.lower()}"
    img.save(output_file, format.upper() if format.upper() != 'JPG' else 'JPEG')
    return output_file


def generate_code128(data, output_path, width=1, height=5, format='PNG'):
    code128_writer = ImageWriter()
    
    output_file = f"{output_path}.{format.lower()}"
    
    code = Code128(data, writer=code128_writer)
    
    temp_file = code.save(output_path, options={
        'module_width': width,
        'module_height': height,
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
            return final_file
        return temp_file
    
    return temp_file


def generate_ean13(data, output_path, width=1, height=5, format='PNG', auto_check=True):
    if auto_check and len(data) == 12:
        check_digit = calculate_ean13_checkdigit(data)
        full_code = data + check_digit
    elif len(data) == 13:
        provided_check = data[-1]
        calculated_check = calculate_ean13_checkdigit(data[:12])
        if provided_check != calculated_check:
            print(f"Warning: Provided check digit {provided_check} does not match calculated {calculated_check}")
        full_code = data
    else:
        raise ValueError("EAN-13 requires 12 digits (without check) or 13 digits (with check)")
    
    ean13_writer = ImageWriter()
    
    code = EAN13(full_code, writer=ean13_writer)
    
    temp_file = code.save(output_path, options={
        'module_width': width,
        'module_height': height,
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
            return final_file, full_code
        return temp_file, full_code
    
    return temp_file, full_code


def read_contents_from_file(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        lines = f.read().splitlines()
    return [line.strip() for line in lines if line.strip()]


def generate_output_filename(data, index, barcode_type):
    safe_name = "".join(c if c.isalnum() or c in ('-', '_') else '_' for c in str(data)[:30])
    return f"barcode_{barcode_type}_{index:03d}_{safe_name}"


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
    
    parser.add_argument('--size', '-s', type=int, default=10,
                       help='QR code: box size (default: 10), Code128/EAN13: module width (default: 1)')
    
    parser.add_argument('--height', type=int, default=5,
                       help='Code128/EAN13: module height (default: 5)')
    
    parser.add_argument('--format', '-F', type=str, default='PNG',
                       choices=['PNG', 'JPG', 'JPEG', 'png', 'jpg', 'jpeg'],
                       help='Output image format (default: PNG)')
    
    parser.add_argument('--error-correction', '--ec', type=str, default='M',
                       choices=['L', 'M', 'Q', 'H', 'l', 'm', 'q', 'h'],
                       help='QR code error correction level: L (7%), M (15%), Q (25%), H (30%) (default: M)')
    
    parser.add_argument('--no-auto-check', action='store_true',
                       help='EAN-13: do not auto-calculate check digit (use provided 13 digits)')
    
    args = parser.parse_args()
    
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
    
    output_dir = args.output
    if len(contents) > 1 or os.path.isdir(output_dir) or not output_dir:
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
    
    barcode_type = args.type.lower()
    format_ext = args.format.upper()
    if format_ext == 'JPG':
        format_ext = 'JPEG'
    
    results = []
    
    for idx, content in enumerate(contents, 1):
        try:
            if len(contents) == 1 and not os.path.isdir(output_dir):
                base_filename = output_dir
            else:
                filename = generate_output_filename(content, idx, barcode_type)
                base_filename = os.path.join(output_dir, filename)
            
            if barcode_type in ['qr', 'qrcode']:
                output_file = generate_qr_code(
                    content, 
                    base_filename, 
                    size=args.size,
                    error_correction=args.error_correction,
                    format=format_ext
                )
                results.append({
                    'index': idx,
                    'content': content,
                    'type': 'QR Code',
                    'output': output_file,
                    'status': 'success'
                })
                print(f"Generated QR Code: {output_file}")
            
            elif barcode_type == 'code128':
                output_file = generate_code128(
                    content,
                    base_filename,
                    width=args.size,
                    height=args.height,
                    format=format_ext
                )
                results.append({
                    'index': idx,
                    'content': content,
                    'type': 'Code128',
                    'output': output_file,
                    'status': 'success'
                })
                print(f"Generated Code128: {output_file}")
            
            elif barcode_type == 'ean13':
                auto_check = not args.no_auto_check
                output_file, full_code = generate_ean13(
                    content,
                    base_filename,
                    width=args.size,
                    height=args.height,
                    format=format_ext,
                    auto_check=auto_check
                )
                results.append({
                    'index': idx,
                    'content': content,
                    'full_code': full_code,
                    'type': 'EAN-13',
                    'output': output_file,
                    'status': 'success'
                })
                print(f"Generated EAN-13: {output_file} (full code: {full_code})")
        
        except Exception as e:
            results.append({
                'index': idx,
                'content': content,
                'type': barcode_type,
                'error': str(e),
                'status': 'failed'
            })
            print(f"Error generating barcode for '{content}': {e}")
    
    print("\n" + "="*50)
    success_count = sum(1 for r in results if r['status'] == 'success')
    fail_count = len(results) - success_count
    print(f"Summary: {success_count} successful, {fail_count} failed")
    
    for result in results:
        if result['status'] == 'success':
            print(f"  [{result['index']}] {result['type']}: {result['content']} -> {result['output']}")
        else:
            print(f"  [{result['index']}] FAILED: {result['content']} - {result['error']}")


if __name__ == '__main__':
    main()
