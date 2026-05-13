# Bladesight 项目对你研究有用的数据总结

## 研究背景
你的 Pipeline：
```
原始波形 → VMD-SWTD降噪 → WGAN-GP/扩散模型超分辨率 → 精确TOA → AoA → 时间位移序列 → WOA-OMP稀疏重构 → 振动参数
```

---

## 一、可用数据集

所有数据集托管在 AWS S3 公共桶 `bladesight-datasets`，格式为 DuckDB `.db` 文件。
加载方式：
```python
from bladesight import Datasets
ds = Datasets['data/intro_to_btt/intro_to_btt_ch02']
df = ds['table/表名']
```

---

### 1. `data/intro_to_btt/intro_to_btt_ch02` — 原始波形数据

| 表名 | 数据内容 | 列 | 说明 |
|------|----------|-----|------|
| `three_generated_pulses` | 模拟生成的3个叶片脉冲信号 | `time`, `data` | 时间(s) + 电压(V) |
| `aluminium_blisk_1200_rpm` | 铝合金blisk在1200RPM下的实测波形 | `time`, `data` | 时间(s) + 电压(V) |

**对你的用处：**
- ✅ 包含**原始时间-电压波形**，可直接用于你的降噪(VMD-SWTD)实验
- ✅ 可作为 TOA 提取精度对比的输入数据
- ✅ 波形数据格式示例（前10行）：
  ```
  time,          data
  0.0,           -0.000595
  0.0333,         0.001061
  0.0667,         0.000026
  0.1000,        -0.002328
  ...
  ```
  时间单位：秒（采样间隔约 0.0333s，即约30Hz采样率 — 注意这是模拟数据）

---

### 2. `data/intro_to_btt/intro_to_btt_ch03` — ToA 和转速数据

来源：Du Toit et al. (2019) 实验数据，5叶片转子，4个涡流探头

| 表名 | 数据内容 | 列 | 数据量 |
|------|----------|-----|--------|
| `du_toit_2017_test_1_opr_zero_crossings` | OPR编码器零交叉时间 | `time` | **791行** (791转) |
| `du_toit_2017_test_1_prox_1_toas` | 探头1的ToA时间戳 | `time` | ~3955行 (791转×5叶片) |
| `du_toit_2017_test_1_mpr_zero_crossings` | MPR编码器零交叉时间 | `time` | 多倍于OPR |

**对你的用处：**
- ✅ **已提取好的 ToA 数据**，可作为你超分辨率重建后 TOA 的验证参考（Ground Truth）
- ✅ OPR 零交叉时间可直接用于 AoA 计算
- ✅ 实测数据，包含真实噪声特征
- ⚠️ 不包含原始波形（ToA已提前提取）

**实验工况：**
- 转子：5叶片
- 转速：升速 950 RPM → 1325 RPM → 降速回 950 RPM
- 总时间：约 41 秒
- 传感器：4个涡流探头（eddy current probes）

---

### 3. `data/intro_to_btt/intro_to_btt_ch05` — 完整4探头数据集

| 表名 | 数据内容 | 列 |
|------|----------|-----|
| `opr_zero_crossings` | OPR零交叉时间 | `time` |
| `prox_1_toas` | 探头1 ToA | `time` |
| `prox_2_toas` | 探头2 ToA | `time` |
| `prox_3_toas` | 探头3 ToA | `time` |
| `prox_4_toas` | 探头4 ToA | `time` |

**对你的用处：**
- ✅ 4探头完整数据，可验证**多探头对齐**流程
- ✅ 用于 SDoF 和 CFF 参数辨识的**对照数据**（与你的 WOA-OMP 结果比较）
- ✅ 可生成完整的叶尖位移序列

**实验参数：**
- 叶片数：**5**
- 叶片半径：**164,000 μm (164 mm)**
- 探头间距：**等间距 19.34°**（累计：19.34°, 38.68°, 58.02°）
- 运行工况：升速 + 降速

---

### 4. `data/intro_to_btt/intro_to_btt_ch06` — 3探头数据（置零与滤波）

| 表名 | 数据内容 | 列 |
|------|----------|-----|
| `opr_zero_crossings` | OPR零交叉时间 | `time` |
| `prox_1_toas` | 探头1 ToA | `time` |
| `prox_2_toas` | 探头2 ToA | `time` |
| `prox_3_toas` | 探头3 ToA | `time` |

**对你的用处：**
- ✅ 用于验证**数据置零、去趋势、滤波**流程
- ✅ 从 AoA → 叶尖位移的完整转换验证

**实验参数：**
- 叶片数：**5**
- 叶片半径：**162,000 μm (162 mm)**（blisk直径324mm）
- 探头间距：探头2距探头1 **10°**，探头3距探头1 **20°**
- 传感器：涡流探头（eddy current probes）
- 运行工况：升速 + 降速

---

## 二、可直接复用的代码/算法

### 1. TOA 提取（作为基线对比）
```python
from bladesight.btt.triggering_criteria import (
    threshold_crossing_interp,              # 线性插值阈值交叉
    threshold_crossing_hysteresis_rising,    # 带滞回上升沿触发
    threshold_crossing_hysteresis_falling    # 带滞回下降沿触发
)

# 用法：
arr_toa = threshold_crossing_interp(arr_time, arr_voltage, threshold=0.5)
```
**对你的用处：** 传统方法基线，对比你的 "降噪+超分辨率" 后 TOA 精度提升

---

### 2. TOA → AoA 转换（直接复用）
```python
from bladesight.btt.aoa import transform_ToAs_to_AoAs, transform_ToAs_to_AoAs_mpr

# OPR编码器（每转1脉冲）
df_AoA = transform_ToAs_to_AoAs(df_opr_zero_crossings, df_probe_toas)
# 输出列: [n(转数), n_start_time, n_end_time, Omega(角速度), ToA, AoA]

# MPR编码器（每转多脉冲，精度更高）
df_AoA = transform_ToAs_to_AoAs_mpr(df_mpr_zero_crossings, df_probe_toas, mpr_sections=5)
```
**对你的用处：** 你的精确TOA → AoA 的计算直接用这个

---

### 3. AoA → 叶片分配 → 多探头对齐（直接复用）
```python
from bladesight.btt import get_rotor_blade_AoAs

rotor_blade_AoA_dfs = get_rotor_blade_AoAs(
    df_opr_zero_crossings,                                    # OPR数据
    [df_prox_1, df_prox_2, df_prox_3, df_prox_4],           # 各探头ToA
    np.cumsum(np.deg2rad(np.array([19.34, 19.34, 19.34]))),  # 探头间距(rad)
    B=5                                                       # 叶片数
)
# 返回: List[pd.DataFrame]，每个叶片一个DataFrame
```

---

### 4. AoA → 叶尖位移序列（直接复用 — 这就是你要的"时间位移序列"）
```python
from bladesight.btt import get_blade_tip_deflections_from_AoAs

df_blade = get_blade_tip_deflections_from_AoAs(
    rotor_blade_AoA_dfs[0],   # 第1片叶片的AoA数据
    blade_radius=164000,       # 叶片半径(μm)
    poly_order=11,             # 多项式去趋势阶数
    filter_order=2,            # Butterworth滤波器阶数
    filter_cutoff=0.3          # 归一化截止频率
)
# 输出关键列:
#   x_p1_filt, x_p2_filt, ...  → 各探头的滤波叶尖位移(μm)
#   pk-pk                       → 峰峰值位移
#   Omega                       → 角速度
#   n                           → 转数
```
**处理步骤：**
1. AoA 归一化（减去均值）
2. × 叶片半径 → 叶尖位移(μm)
3. 多项式拟合去趋势（去除与转速成正比的静态漂移）
4. Butterworth低通滤波
5. 计算峰峰值

---

### 5. 振动参数辨识 — SDoF 方法（对照方法）
```python
from bladesight.btt.infer import perform_SDoF_fit

result = perform_SDoF_fit(
    df_blade,           # 叶尖位移DataFrame
    n_start=500,        # 共振区间起始转数
    n_end=600,          # 共振区间结束转数
    EOs=np.arange(1,20) # 搜索的引擎阶次范围
)
# 输出:
# {
#     "omega_n": 固有频率(Hz),
#     "zeta": 阻尼比,
#     "delta_st": 静变形(μm),
#     "phi_0": 相位(rad),
#     "EO": 激振阶次
# }
```
**对你的用处：** 与你的 WOA-OMP 稀疏重构结果进行对比

---

### 6. 振动参数辨识 — CFF 方法（对照方法）
```python
from bladesight.btt.infer import perform_CFF_fit

result = perform_CFF_fit(
    df_blade,
    n_start=500,
    n_end=600,
    EOs=np.arange(1,20),
    extra_revolutions=1
)
# 输出:
# {
#     "df_cff_params": DataFrame(列: A, B, C, X(振幅), phi(相位), n),
#     "EO": 激振阶次
# }
```
**对你的用处：** CFF 比 SDoF 快 ~2666 倍，另一个对比基准

---

## 三、实验硬件参数汇总

| 参数 | ch03 数据集 | ch05 数据集 | ch06 数据集 |
|------|------------|------------|------------|
| 叶片数 | 5 | 5 | 5 |
| 叶片半径 | - | 164 mm | 162 mm |
| 探头类型 | 涡流探头(eddy current) | 涡流探头 | 涡流探头 |
| 探头数 | 4 | 4 | 3 |
| 探头间距 | - | 19.34°等间距 | 10°, 20° |
| 转速范围 | 950~1325 RPM | 同转子 | 同转子 |
| 运行模式 | 升速+降速 | 升速+降速 | 升速+降速 |
| 数据来源 | Du Toit et al. (2019) | 同系列实验 | 同系列实验 |
| 总转数 | 791 | - | - |

---

## 四、对你研究各环节的适用性评估

| 你的研究环节 | 可用资源 | 评分 |
|-------------|---------|------|
| **VMD-SWTD 降噪** | ch02原始波形数据可做输入 | ⭐⭐ (数据量有限) |
| **WGAN-GP/扩散模型训练** | 需要高/低采样率配对数据，项目**无此类数据** | ❌ (需自行采集) |
| **TOA 提取精度验证** | 传统阈值法作为基线对比 | ⭐⭐⭐ |
| **TOA → 位移序列** | 完整pipeline直接复用 (AoA→对齐→位移) | ⭐⭐⭐⭐⭐ |
| **WOA-OMP 稀疏重构对比** | SDoF + CFF 两种经典方法可做对照 | ⭐⭐⭐⭐ |
| **端到端验证** | 从ToA到振动参数的完整流程 | ⭐⭐⭐⭐ |

---

## 五、关键局限性

1. **无高/低采样率配对数据** — 你训练WGAN-GP需要的配对波形数据，项目中没有
2. **ch02的原始波形数据量较小** — 仅3个脉冲的模拟数据和1组实测数据
3. **ch03-ch06只有ToA，无原始波形** — 无法用于降噪或超分辨率训练
4. **仅5叶片转子** — 工程实际中叶片数通常更多(30-80+)
5. **转速范围有限** — 仅950-1325 RPM

---

## 六、建议的使用策略

```
你的数据（自行采集）          Bladesight 贡献
─────────────────────────   ─────────────────────────
高/低采样率配对波形   ────→  训练 WGAN-GP
                            │
你的降噪后波形       ────→  threshold_crossing_interp() ─→ 精确 TOA
                            │
                            ↓
                    transform_ToAs_to_AoAs()        ─→ AoA
                            │
                            ↓
                    get_rotor_blade_AoAs()          ─→ 叶片对齐
                            │
                            ↓
                    get_blade_tip_deflections_from_AoAs() ─→ 时间位移序列
                            │
              ┌─────────────┼─────────────┐
              ↓             ↓             ↓
    你的WOA-OMP      perform_SDoF_fit   perform_CFF_fit
    (稀疏重构)        (对照方法1)        (对照方法2)
              │             │             │
              └─────────────┼─────────────┘
                            ↓
                      对比振动参数精度
```
