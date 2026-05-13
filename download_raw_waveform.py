"""
Bladesight Ch02 原始电压波形数据下载脚本
========================================
数据集包含：
1. aluminium_blisk_1200_rpm - 2MHz采样率的真实涡流探头波形（5叶片，1200RPM，2千万采样点）
2. three_generated_pulses - 模拟生成的3个脉冲信号（干净版）
3. three_generated_pulses_noisy - 模拟生成的3个脉冲信号（带噪声版）

使用方法：
    pip install duckdb s3fs yaspin pandas numpy
    python download_raw_waveform.py
"""
import os
import pathlib
import numpy as np
import duckdb
import s3fs
import pandas as pd
from yaspin import yaspin

# ========== 配置保存路径 ==========
# 默认保存到桌面，你可以修改为任意路径
OUTPUT_DIR = pathlib.Path.home() / "Desktop" / "bladesight_raw_waveform"
# OUTPUT_DIR = pathlib.Path("./raw_waveform_data")  # 或者保存到当前目录
# ===================================

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# S3 数据集路径
DATASET_S3_PATH = "bladesight-datasets/intro_to_btt/intro_to_btt_ch02"
LOCAL_DB_PATH = OUTPUT_DIR / "intro_to_btt_ch02.db"

# 采样率
SAMPLING_RATE = 2_000_000  # 2 MHz

print("=" * 60)
print("  Bladesight Ch02 原始电压波形数据下载")
print("=" * 60)
print(f"\n保存目录: {OUTPUT_DIR}")
print(f"S3 路径:  {DATASET_S3_PATH}.db")

# ---- Step 1: 从 S3 下载 .db 文件 ----
print("\n[1/3] 正在从 AWS S3 下载数据库文件 (约49MB)...")
s3 = s3fs.S3FileSystem(anon=True)

with yaspin(text="下载中...") as spinner:
    s3.download(DATASET_S3_PATH + ".db", str(LOCAL_DB_PATH))
    spinner.ok("✅")

print(f"      已下载: {LOCAL_DB_PATH}")
print(f"      文件大小: {LOCAL_DB_PATH.stat().st_size / 1024 / 1024:.2f} MB")

# ---- Step 2: 读取数据库，导出 CSV ----
print("\n[2/3] 正在读取数据库并导出 CSV 文件...")

con = duckdb.connect(str(LOCAL_DB_PATH))
tables = con.execute("SHOW TABLES").fetchdf()
print(f"      数据库中的表: {tables['name'].tolist()}")

exported_files = []

for table_name in tables['name'].tolist():
    if table_name == "metadata":
        continue

    print(f"\n      --- {table_name} ---")
    df = con.execute(f"SELECT * FROM {table_name}").fetchdf()

    # 对 aluminium_blisk_1200_rpm 生成时间列（原始只有volt列）
    if table_name == "aluminium_blisk_1200_rpm":
        dt = 1.0 / SAMPLING_RATE
        df.insert(0, 'time', np.arange(len(df)) * dt)
        print(f"      采样率: {SAMPLING_RATE/1e6:.0f} MHz")
        print(f"      采样间隔: {dt*1e6:.2f} μs")
        print(f"      总时长: {df['time'].iloc[-1]:.4f} 秒")

    print(f"      行数: {len(df):,}")
    print(f"      列: {df.columns.tolist()}")

    csv_path = OUTPUT_DIR / f"{table_name}.csv"
    df.to_csv(csv_path, index=False)
    file_size = csv_path.stat().st_size / 1024 / 1024
    print(f"      ✅ 已保存: {csv_path.name} ({file_size:.2f} MB)")
    exported_files.append((csv_path.name, file_size))

# 导出元数据
try:
    df_meta = con.execute("SELECT * FROM metadata").fetchdf()
    meta_path = OUTPUT_DIR / "metadata.csv"
    df_meta.to_csv(meta_path, index=False)
    exported_files.append(("metadata.csv", meta_path.stat().st_size / 1024))
except Exception:
    pass

con.close()

# ---- Step 3: 打印汇总 ----
print("\n" + "=" * 60)
print("  [3/3] ✅ 下载完成！")
print("=" * 60)
print(f"\n  保存目录: {OUTPUT_DIR}")
print(f"\n  文件列表:")
print(f"  {'文件名':<40} {'大小':>10}")
print(f"  {'-'*40} {'-'*10}")
for fname, fsize in exported_files:
    if fsize > 1:
        print(f"  {fname:<40} {fsize:>7.2f} MB")
    else:
        print(f"  {fname:<40} {fsize*1024:>7.1f} KB")

print(f"""
  数据说明:
  ┌─────────────────────────────────────────────────────────┐
  │ aluminium_blisk_1200_rpm.csv                            │
  │   - 列: time(秒), volt(电压V)                          │
  │   - 采样率: 2 MHz (2,000,000 Hz)                       │
  │   - 采样点: 20,000,000 个                              │
  │   - 时长: 10 秒                                        │
  │   - 工况: 5叶片铝合金blisk, 1200RPM, 涡流探头          │
  ├─────────────────────────────────────────────────────────┤
  │ three_generated_pulses.csv (干净版)                     │
  │   - 列: time(秒), data(电压V)                          │
  │   - 3个模拟脉冲, 3000个采样点                          │
  ├─────────────────────────────────────────────────────────┤
  │ three_generated_pulses_noisy.csv (噪声版)              │
  │   - 列: time(秒), data(电压V)                          │
  │   - 同上 + 高斯噪声                                    │
  │   - 适合测试 VMD-SWTD 降噪算法                        │
  └─────────────────────────────────────────────────────────┘
""")
