# Fhoe-Rail · Linux 云游戏适配（进行中 / 未完成）

> 本仓库是 [linruowuyin/Fhoe-Rail](https://github.com/linruowuyin/Fhoe-Rail) 的 **Linux / 云游戏网页版适配分支**，随调试持续更新，接口可能频繁变动。

## ⚠️ 当前状态

**未完成 / 进行中**。核心走图流程仍存在若干未解决问题（见文末「已知问题」），尚不能当作稳定可用工具。

## 背景

原版 Fhoe-Rail 面向 **Windows 本地客户端**，键鼠通过 `win32` API 注入。本分支的目标是让它在 **Linux 服务器** 上，通过浏览器（Chrome DevTools Protocol + X11）驱动 **云·星穹铁道网页版** 跑图。

## 已做改动（相对上游 7bfbd63）

| 文件 | 改动 |
| --- | --- |
| `utils/drivers/win32shim.py` | 新增：win32 API 桩实现，让原 Windows 驱动接口在 Linux 下可调用 |
| `utils/drivers/cdp_bridge.py` | 新增：CDP 输入桥接；剥离 `requestPointerLock({unadjustedMovement})` 触发兼容；同步页面 Pinia `gameMouse` store 状态 |
| `utils/drivers/_x11.py` | 新增：X11 XTEST 键鼠注入 |
| `utils/drivers/mouse_event.py` | DPI 返回异常（桩返回 0）时回退 `scale=1.0`，修复视角旋转 / 校准全部失效（角色朝向偏、路线整体跑偏） |
| `utils/flows/combat.py` | 主界面 / 战斗状态识别限定搜索区域，避免把大世界画面误判为主界面导致跳过战斗 |
| `utils/flows/handle.py` | 梦境空间过场等待时长调整 |
| `utils/core/thresholds.py` | 各类识别阈值调整 |
| `utils/vision/assets.py` | 地图收缩按钮搜索区域调整 |
| `fhoe.py` | 入口适配 |
| `map/SilverWolfLv999/map_test_fight.json` | 测试用地图 |

## 已知问题（未解决）

1. **梦境空间（4-3_6）路线拐弯偏早**：`w`（前进时长）与 `d`（右移时长）数值仍在标定，`w=1.9 / 2.3 / 2.5` 均未能到位。
2. **传送点识别不稳定**：地图界面 `map_4-3_point_6` 模板匹配波动大（正常 0.99+，异常时 0.49）。
3. **X11 键鼠注入存在约 0.4s 起步延迟**：日志下发按键到画面响应之间有空转。
4. **云端地图布局偶发变化**：同一区域不同时段锚点数量 / 布局不一致，需进一步确认与游戏内状态的关系。

## 使用说明（暂）

```bash
# 依赖：Chrome(CDP 9222) + Xvfb/Xtigervnc(:1) + xfwm4
DISPLAY=:1 XAUTHORITY=/root/.Xauthority python fhoe.py --map 4-3_6
```

其余用法与原项目一致，详见原 README。

## 声明

- 原项目版权归原作者所有；本分支仅供学习、研究使用。
- 请遵守游戏用户协议与相关法律法规，勿用于违规用途。
