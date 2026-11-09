我需要 processGoogleFonts 重写离线字体 CSS。识别 https://fonts.gstatic.com/ 的 url(...) 后紧跟 format(...)，两处允许空白、URL 可无引号或配对单/双引号，format 用单/双引号且格式名大小写不敏感。只支持 truetype/woff/woff2/opentype；其他来源或格式保持原文。filename 取 URL pathname 的最后一段去掉最后扩展名（忽略查询和 fragment），替换为 https://${baseUrl}/static/fonts/${filename}.${extension}。保留其余 CSS 字符与引号。fontFiles 按首次出现顺序记录原 URL、filename、extension，同一原 URL 仅记一次，但所有出现都替换；不同查询视为不同 URL。

请保留现有导出接口与其他行为；只需修改 workspace 内源码，无需安装依赖或构建。
