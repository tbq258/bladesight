"""
极简版：直接下载 Bladesight 原始波形数据到桌面
================================================
只需运行：
    pip install s3fs duckdb pandas numpy
    python download_to_desktop_simple.py

数据会保存到：~/Desktop/bladesight_raw_waveform/
"""
import pathlib
import numpy as np
import duckdb
import s3fs

# 保存到桌面
desktop = pathlib.Path.home() / "Desktop" / "bladesight_raw_waveform"
desktop.mkdir(parents=True, exist_ok=True)

db_path = desktop / "intro_to_btt_ch02.db"

# 1. 从 AWS S3 下载（公开数据，无需账号）
print("正在从 AWS 下载数据 (约49MB)...")
s3 = s3fs.S3FileSystem(anon=True)
s3.download("bladesight-datasets/intro_to_btt/intro_to_btt_ch02.db", str(db_path))
print(f"✅ 数据库已下载: {db_path}")

# 2. 导出为 CSV
con = duckdb.connect(str(db_path))

# 核心数据：2MHz 真实涡流探头波形
print("\n正在导出 aluminium_blisk_1200_rpm (2千万采样点)...")
df = con.execute("SELECT * FROM aluminium_blisk_1200_rpm").fetchdf()
df.insert(0, 'time', np.arange(len(df)) / 2_000_000.0)  # 2MHz采样率
df.to_csv(desktop / "aluminium_blisk_1200_rpm.csv", index=False)
print(f"✅ 已保存 ({len(df):,} 行): aluminium_blisk_1200_rpm.csv")

# 模拟脉冲（干净版）
df2 = con.execute("SELECT * FROM three_generated_pulses").fetchdf()
df2.to_csv(desktop / "three_generated_pulses.csv", index=False)
print(f"✅ 已保存 ({len(df2):,} 行): three_generated_pulses.csv")

# 模拟脉冲（噪声版）
df3 = con.execute("SELECT * FROM three_generated_pulses_noisy").fetchdf()
df3.to_csv(desktop / "three_generated_pulses_noisy.csv", index=False)
print(f"✅ 已保存 ({len(df3):,} 行): three_generated_pulses_noisy.csv")

con.close()

print(f"\n{'='*50}")
print(f"全部完成！数据已保存到:")
print(f"  {desktop}/")
print(f"{'='*50}")
