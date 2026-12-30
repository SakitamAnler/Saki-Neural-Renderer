# 离线报告

## Sub-features

制作路线、八个引擎验证项、工程声明与扫描范围。

## How to get to it (user POV)

运行 `$page = .\Saki.cmd report --effect rr`，打开 `$page` 的文件。报表和 `preflight.json` 应在同一目录。先从制作路线选择资产类型、用途和效果，核对条件步骤和复制的指令。双击根目录的 `Saki.cmd` 会请求打开报告，缺少运行环境时只打开静态规划页。

## Driving it with Playwright

若本机已有 Playwright 和 Chromium，运行 `node tools/check-report.cjs "$page" Artifacts/browser-proof`。可用 `SAKI_BROWSER` 指定本机浏览器程序。脚本用临时无头浏览器离线切换每个选项、展开扫描范围、往返两页并检查四种窗口宽度。成功时输出 `SAKI_BROWSER_PASS`。未安装时手工核对目标、数据、切换与小窗布局，并标注网络请求及自动检查未验证。

## Gotchas

仓库中的静态模板默认只有规划，不能当作本机结果。带数据的页面是生成时的快照。重测需要新生成。截图和数据不要直接公开。
