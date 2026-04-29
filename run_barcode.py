#!/usr/bin/env python3
"""
条码生成脚本 - 便捷配置版
直接修改下面的配置参数，然后运行此脚本即可

使用方法:
1. 修改下面的配置参数
2. 运行: python3 run_barcode.py
"""
import subprocess
import sys
import os

# ==============================================
# 配置区域 - 直接修改这些参数即可
# ==============================================

# 输入方式选择 (二选一)
INPUT_MODE = "file"  # "file" 或 "string"

# 方式1: 从文件读取 (每行一个条码内容)
INPUT_FILE = "test_contents.txt"  # 输入文件路径

# 方式2: 直接输入字符串 (当 INPUT_MODE = "string" 时使用)
INPUT_STRING = "Hello World 123"

# 条码类型选择
# 可选: "qr" (QR码，支持中文), "code128" (不支持中文), "ean13" (13位商品条码)
BARCODE_TYPE = "qr"

# 输出目录
OUTPUT_DIR = "output"

# 输出格式
# 可选: "PNG", "JPG", "JPEG"
OUTPUT_FORMAT = "PNG"

# ==============================================
# QR码专用配置 (仅当 BARCODE_TYPE = "qr" 时生效)
# ==============================================
QR_CONFIG = {
    "box_size": 10,      # 每个方块的像素大小 (默认: 10)
    "border": 4,          # 边框宽度 (方块数，最小4，默认: 4)
    "error_correction": "M",  # 容错级别: L(7%), M(15%), Q(25%), H(30%)
}

# ==============================================
# 尺寸控制 (多种方式，任选其一)
# ==============================================
SIZE_CONTROL = {
    # 方式1: 直接控制模块大小 (最精确)
    "module_width": 1.0,    # 每个模块的宽度 (默认: 1.0)
    "module_height": 5.0,   # 每个模块的高度 (默认: 5.0)
    
    # 方式2: 通过目标尺寸控制 (模块大小自动计算，不使用后期缩放)
    "target_width": None,   # 目标宽度 (像素)，例如: 400
    "target_height": None,  # 目标高度 (像素)，例如: 100
    "total_height": None,   # 总高度 (--target-height的别名)
    
    # 方式3: 通过宽高比控制
    "aspect_ratio": None,   # 宽高比 (宽度/高度)，例如: 2.5 表示宽度是高度的2.5倍
}

# ==============================================
# EAN-13专用配置
# ==============================================
EAN13_CONFIG = {
    "no_auto_check": False,  # 是否禁用自动校验位计算 (默认: False，自动计算)
}

# ==============================================
# 预设配置示例 (取消注释即可使用)
# ==============================================

# 示例1: 生成中文QR码
# BARCODE_TYPE = "qr"
# INPUT_FILE = "test_contents.txt"
# OUTPUT_DIR = "output_qr_chinese"

# 示例2: 生成Code128，指定总高度100像素
# BARCODE_TYPE = "code128"
# INPUT_FILE = "test_contents_ascii.txt"
# OUTPUT_DIR = "output_code128"
# SIZE_CONTROL["total_height"] = 100

# 示例3: 生成EAN-13，自动修正校验位
# BARCODE_TYPE = "ean13"
# INPUT_FILE = "test_ean13.txt"
# OUTPUT_DIR = "output_ean13"

# 示例4: 生成宽高比为2.5的条码
# BARCODE_TYPE = "code128"
# INPUT_STRING = "TEST-001"
# OUTPUT_DIR = "output_ratio"
# SIZE_CONTROL["aspect_ratio"] = 2.5

# ==============================================
# 执行区域 - 一般不需要修改
# ==============================================

def build_command():
    cmd = [sys.executable, "barcode_generator.py"]
    
    # 输入方式
    if INPUT_MODE == "file":
        cmd.extend(["--file", INPUT_FILE])
    else:
        cmd.extend(["--data", INPUT_STRING])
    
    # 条码类型
    cmd.extend(["--type", BARCODE_TYPE])
    
    # 输出
    cmd.extend(["--output", OUTPUT_DIR])
    cmd.extend(["--format", OUTPUT_FORMAT])
    
    # QR码配置
    if BARCODE_TYPE in ["qr", "qrcode"]:
        cmd.extend(["--box-size", str(QR_CONFIG["box_size"])])
        cmd.extend(["--border", str(QR_CONFIG["border"])])
        cmd.extend(["--error-correction", QR_CONFIG["error_correction"]])
    
    # 模块大小
    cmd.extend(["--module-width", str(SIZE_CONTROL["module_width"])])
    cmd.extend(["--module-height", str(SIZE_CONTROL["module_height"])])
    
    # 目标尺寸
    if SIZE_CONTROL["target_width"]:
        cmd.extend(["--target-width", str(SIZE_CONTROL["target_width"])])
    if SIZE_CONTROL["target_height"]:
        cmd.extend(["--target-height", str(SIZE_CONTROL["target_height"])])
    if SIZE_CONTROL["total_height"]:
        cmd.extend(["--total-height", str(SIZE_CONTROL["total_height"])])
    if SIZE_CONTROL["aspect_ratio"]:
        cmd.extend(["--aspect-ratio", str(SIZE_CONTROL["aspect_ratio"])])
    
    # EAN-13配置
    if BARCODE_TYPE == "ean13" and EAN13_CONFIG["no_auto_check"]:
        cmd.append("--no-auto-check")
    
    return cmd


def main():
    print("=" * 60)
    print("条码生成脚本 - 便捷配置版")
    print("=" * 60)
    print(f"条码类型: {BARCODE_TYPE}")
    print(f"输入方式: {INPUT_MODE}")
    if INPUT_MODE == "file":
        print(f"输入文件: {INPUT_FILE}")
    else:
        print(f"输入内容: {INPUT_STRING}")
    print(f"输出目录: {OUTPUT_DIR}")
    print(f"输出格式: {OUTPUT_FORMAT}")
    print("=" * 60)
    
    cmd = build_command()
    print(f"\n执行命令: {' '.join(cmd)}\n")
    
    try:
        result = subprocess.run(cmd, cwd=os.path.dirname(os.path.abspath(__file__)))
        if result.returncode == 0:
            print("\n✓ 条码生成完成！")
        else:
            print(f"\n✗ 条码生成失败，返回码: {result.returncode}")
    except Exception as e:
        print(f"\n✗ 执行出错: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
