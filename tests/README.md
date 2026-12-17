# 自动化测试

这里的 9 个文件共包含 71 项测试。它们只在开发和发布前运行，玩家无需下载或执行。

| 文件 | 项数 | 主要检查内容 |
| --- | ---: | --- |
| [test_coaches.py](test_coaches.py) | 6 | 三款客车的五种驾驶室、面板位置、车内镜与材质保留 |
| [test_comfort.py](test_comfort.py) | 11 | 转向、制动、G 力计算与过期数据清除 |
| [test_desktop.py](test_desktop.py) | 10 | Steam 库检测、缓存损坏、安装回退、冲突保护、显示调节 |
| [test_glass.py](test_glass.py) | 8 | 转向灯、直行判断、箭头、路线边界与旧版叠加层 |
| [test_navigator.py](test_navigator.py) | 5 | 小地图分岔识别、平行路线、重新匹配、游戏进程检查 |
| [test_pilot.py](test_pilot.py) | 10 | 弯道几何、真实路网、立交高度、岔路与旧版舒适值切换 |
| [test_planning.py](test_planning.py) | 7 | 连续弯道、减速距离、出弯后的建议速度更新 |
| [test_sectors.py](test_sectors.py) | 8 | 区块完整性、节点计数和相邻车道衔接 |
| [test_unmatched.py](test_unmatched.py) | 6 | 道路失配时保留实际速度与 G 力，重新匹配后清除旧建议 |

## 运行方法

在仓库根目录执行。完整测试需要先按[构建说明](../docs/BUILD.md)准备 Python 依赖、原生渲染器和本地地图索引。车型测试还会读取本机的游戏 DLC。只改了某一项功能时，可用文件名筛选。

~~~powershell
.\scripts\test.cmd
.\scripts\test.cmd -p test_sectors.py -v
~~~

地图回放依赖真实道路。请让环境变量 `CURVEPILOT_TEST_MAPS` 指向同时含有 `roads.bin` 和 `junctions.bin` 的目录。索引和自测生成的本地模组不应提交到仓库。
