我需要 googleFontHref 生成可直接请求的 Google Fonts CSS2 URL。每个字体名用 encodeURIComponent 编码（包括空格、&、+、中文）；每个非空 weights 数组都输出 wght 轴，包括单个权重。权重去重后数值升序，不修改输入。斜体时依次输出全部 0 权重元组、全部 1 权重元组。保留 header 默认 [400,700]、body/code 默认 [400,600] 和 body 默认斜体；空数组不输出 wght 轴，includeItalic 仍生效。

请保留现有导出接口与其他行为；只需修改 workspace 内源码，无需安装依赖或构建。
