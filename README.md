# CurvePilot

**欧卡 2 客车挡风玻璃 HUD** · Windows x64 · DX11 · 单机

CurvePilot 根据前方道路的曲率估算过弯建议时速，把方向、距离、路线和 G 力负荷投到驾驶室玻璃上。转动视角时，HUD 会跟着车内的固定位置移动。

[下载 Windows 版 v0.7.2](https://github.com/WalkinDream05/CurvePilot/releases/download/v0.7.2/CurvePilot-0.7.2-Coaches-win64.zip) · [发行说明与 SHA-256](https://github.com/WalkinDream05/CurvePilot/releases/tag/v0.7.2) · [安装与卸载](docs/使用说明.md) · [从源码构建](docs/BUILD.md)

| 正常匹配 | 道路暂时失配 |
|:---:|:---:|
| ![右弯提示、建议时速与导航路线](docs/hud.png) | ![黄色定位图标和青色实际车速](docs/no-road.png) |
| 中间显示建议时速，箭头下方显示转向距离 | 中间显示短横线，右侧青色数字为实际车速 |

上图是助手渲染的预览。建议时速按横向舒适值估算，转向过快或同时急刹仍可能影响乘客满意度。助手不控制方向、油门或制动。

## 运行条件

- Steam 版 Euro Truck Simulator 2、Coaches DLC、Windows x64 和 DirectX 11。已测试游戏版本为 1.62.4.2s。
- MAN Lion’s Coach 2024、Scania Touring 2023 和 Volvo 9700 2023 均已在游戏中确认 HUD 显示正常。请使用原厂车内后视镜。
- 需自行安装 [ReShade](https://reshade.me/) 6.9.0 完整插件版。当前助手只接受经过校验的运行库版本。请勿在多人游戏中使用。
- 玩家无需安装 Python 或编译器。其他车厢改装、第三方地图和未来的游戏版本可能不兼容。

## 第一次使用

1. 退出欧卡。下载并完整解压 **CurvePilot-0.7.2-Coaches-win64.zip**，保留和 `CurvePilot.exe` 同目录的 `_internal` 文件夹。
2. 打开 `CurvePilot.exe`，在「管理」页核对游戏目录和组件，点「生成并安装」。助手会在本机读取游戏文件、建立地图索引并生成适配模组。
3. 启动欧卡单机，按游戏提示加载遥测插件。在模组管理器中启用 **CurvePilot - Coaches 0.7**，停用旧的 MAN Glass 面板。助手版本为 0.7.2，游戏内模组版本仍为 0.7.0。
4. 进入驾驶室，保持助手运行即可。可最小化，关闭助手会停止显示。后续也能从助手一键启动游戏。

**已经安装 Coaches 0.7 的玩家**只需关掉旧助手并打开新版，新索引会自动生成。请勿同时运行两版助手。

## 预测与隐私

- 默认前瞻 420 米，横向舒适值为 3.3 m/s²。降低舒适值可得到更保守的建议。
- 分岔时优先识别右下角导航。导航不明确时参考单侧转向灯。未打灯且直行出口明确时优先直行。这些辅助功能都可关闭。
- 游戏在前台且需要判断分岔时，助手会在本机读取小地图区域，不保存截图。遥测、索引与图形渲染均在本机处理。
- 游戏更新后如遇异常，请先停用模组。[提交问题](https://github.com/WalkinDream05/CurvePilot/issues)时请注明游戏版本、车型和复现步骤。请勿上传个人存档、原始地图或本机生成的 `CurvePilot_Coaches_07.scs`。

## English

CurvePilot estimates comfortable cornering speeds for ETS2 coaches and displays guidance on an in-cab HUD. Download the **Windows ZIP** under [Releases](https://github.com/WalkinDream05/CurvePilot/releases), extract the entire folder, and run `CurvePilot.exe`. The assistant currently has a Chinese interface. Requires the Coaches DLC, DX11 and ReShade 6.9.0 with full add-on support. Single-player only. The game mod is generated locally from your own files.

## 仓库目录

| 目录 | 内容 |
| --- | --- |
| [src/](src/) | 桌面助手、路网解析、速度预测和 HUD 数据。程序入口为 [app.py](src/app.py) |
| [tests/](tests/) | 9 个测试文件和[测试说明](tests/README.md)，供开发者验证改动 |
| [scripts/](scripts/) | 编译、打包、测试脚本和图标生成工具 |
| [native/](native/) | 渲染器、插件的 C++ 源码及 [预编译 DLL](native/bin/) |
| [assets/](assets/) | 安装器使用的面板模板、遥测和渲染插件 |
| [model/](model/) | 自制 HUD 面板的模型生成源码 |
| [docs/](docs/) | 玩家指南、构建说明和预览图 |
| [licenses/](licenses/) | 第三方组件许可声明 |

## 使用与分享

CurvePilot 是非官方玩家工具，源码公开，限非商业使用。详见 [CurvePilot 非商业使用许可协议 1.0](LICENSE.md) 和[第三方许可](licenses/)。

- 可以免费使用、修改、转载和发布非商业改版。自用修改无需公开。
- 转载须署名 **WalkinDream05**、附上[原仓库链接](https://github.com/WalkinDream05/CurvePilot)，并保留许可和版权声明。发布改版还须标明改动、注明非官方版本，并公开改动源码或完整补丁。
- 视频和直播可以获得平台分成和自愿打赏。未经授权，不得出售模组、设置付费下载或捆绑销售。

**[License](LICENSE.md)** · Non-commercial use, modification and free redistribution are allowed with attribution, a link to the original repository and the license notices. Published modifications must be identified and their source changes made public. Video and livestream revenue sharing and voluntary tips are allowed. Charging for the mod is prohibited.
