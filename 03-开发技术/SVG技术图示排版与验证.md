---
title: "SVG 技术图示：坐标、中文排版与图文一致性"
category: "开发技术"
tags: ["SVG", "技术文档", "可视化"]
date: 2026-12-28
updated: 2026-12-28
status: published
publish: true
topic_id: svg-technical-diagram-layout
---

# SVG 技术图示：坐标、中文排版与图文一致性

## 一、技术图示优先描述关系

技术架构图的价值是清楚表达组件职责、边界、连接方向及状态关系，而非在图里重复文章标题或堆砌段落。SVG 使用矢量几何和文字，适合缩放的技术流程图。

![技术语义、坐标布局、XML和浏览器渲染四层检查](assets/svg-technical-diagram-layout.svg)

## 二、坐标与文本

viewBox 定义用户坐标空间，显示尺寸决定它怎样映射到页面；preserveAspectRatio 控制比例与对齐。text、tspan 支持文字定位，字体、字号和实际字形决定真实占用宽度。中文字体缺失会触发字体回退，不能假定所有设备字形相同。设计者需要给文本留足宽度和行高，技术名词不应强行压小到不可读。

## 三、最小可用 SVG

```xml
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 100">
  <rect x="8" y="8" width="304" height="84" rx="10"
        fill="#f7f8fb" stroke="#45677c"/>
  <text x="160" y="56" font-size="18"
        text-anchor="middle" fill="#183447">Protocol layer</text>
</svg>
```

图中不嵌入隐藏脚本、外链字体或 HTML。在需要强制一致的字体时，可评估文字转路径的可访问性代价，保留 Markdown 的替代文本。

## 四、质量验收

先以实际协议或工程模型审查节点与箭头，再 XML 解析并检查 viewBox、溢出、颜色对比、文字可读性。最后在桌面与手机宽度渲染，验证相对路径和图像尺寸。结构检查通过不代表图的技术内容或视觉质量已经正确。示例只是简洁的 SVG 布局片段。

## 参考资料

- [W3C SVG coordinate systems](https://www.w3.org/TR/SVG2/coords.html)
- [W3C SVG text](https://www.w3.org/TR/SVG2/text.html)
