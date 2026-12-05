# 设计原理与技法库

本文件不讲具体模板，讲**做出好看页面所必需的判断力**。

只读模板的 AI 遇到「能不能换个风格」「这个再精致点」就无能为力。本文件把风格拆成可组合的部件，让你能自己拼出第四种、第五种风格，也能判断一个页面为什么难看。

三个成品模板见 [style-3d-gallery.md](style-3d-gallery.md)、[style-watercolor.md](style-watercolor.md)、[style-pixel-adventure.md](style-pixel-adventure.md)。选型指南见 [showcase-styles.md](showcase-styles.md)。

---

## 一、风格由三层决定

任何风格都是三层叠加的结果。改风格时逐层改，不要只改一层。

| 层 | 决定什么 | 换这一层的效果 |
|---|---|---|
| **气质层** | 配色、字体、质感 | 观感完全不同，但结构不变 |
| **结构层** | 版式、节奏、留白 | 决定信息读起来顺不顺 |
| **动效层** | 入场、转场、交互反馈 | 决定页面「活不活」 |

**常见错误**：只换配色不动结构，看起来像同一个模板换皮。真正的风格差异在结构层。

举例：3D 画廊和水彩绘本的气质层天差地别（深色 vs 纸色），但结构层也真的不同——前者是横向封面流，后者是左右跨页。只把水彩配色套到 3D 结构上，得到的是「深色水彩」，不是新风格。

---

## 二、气质层

### 2.1 配色：先定色板，再写样式

**不要边写边挑颜色。** 先定一套限定色板，全页只用它。

限定色板的好处：颜色少所以统一，统一所以显得专业。真实照片本身颜色丰富，页面底色越克制，照片越突出。

三个可用的色板方向：

| 方向 | 底色 | 文字 | 强调色 | 适用 |
|---|---|---|---|---|
| 暗调仪式感 | `#07070a` | `#f2efe9` | `#e0a458` 暖金 | 年度回顾、纪念 |
| 纸本温润 | `#f5efe3` | `#3b3229` | `#b9613f` 赭红 | 亲子、童年、手账 |
| 复古游戏 | `#1a1c2c` | `#f4f4f4` | `#ffcd75` 亮黄 | 活泼、游戏感 |

复古游戏方向直接用 SWEETIE-16（TIC-80 的 16 色）：

```
#1a1c2c #5d275d #b13e53 #ef7d57 #ffcd75 #a7f070 #38b764 #257179
#29366f #3b5dc9 #41a6f6 #73eff7 #f4f4f4 #94b0c2 #566c86 #333c57
```

用真实主机色板不是复古，是**借它已经被验证过的配色关系**。自己随手挑的 16 个颜色几乎必然不协调。

**反例**：页面用了 7 种强调色——金、红、绿、蓝、紫、青、白。看起来像调色板测试，没有任何视觉焦点。

**正例**：全页只用暖金一种强调色，只出现在数字、标签、细线三处。

### 2.2 字体：不能用外部字体，用系统字体栈

平台禁止加载远程字体，所以只能用系统自带字体。写法是按风格排好回退顺序：

```css
/* 衬线温润感 */
font-family: "Songti SC", "Noto Serif CJK SC", "Source Han Serif SC", Georgia, serif;

/* 手写绘本感 */
font-family: "Kaiti SC", "STKaiti", "KaiTi", "Noto Serif CJK SC", serif;

/* 等宽游戏感 */
font-family: "Courier New", "Cascadia Mono", Consolas, "Noto Sans Mono CJK SC", "Microsoft YaHei", monospace;
```

**数字用衬线体**（Georgia）配宋体正文，比全篇统一字体更有设计感。这是最省力的精致化手段之一。

**反例**：全页正文和数字都用同一个字体，数字显得扁平。

**正例**：月份大数字用 Georgia 衬线，说明文字用系统宋体。

### 2.3 质感：让平面有材料感

质感是「贵」和「廉价」的分界线。纯色背景永远显得简陋。

| 质感 | 做法 | 适用 |
|---|---|---|
| 纸纹 | `body::before` 叠一层 SVG 噪声（`feTurbulence`），透明度 0.12–0.16 | 纸本、绘本、手账 |
| 抖动点阵 | `repeating-conic-gradient` 做 2×2 棋盘格，`background-size: 8px` | 像素、复古 |
| 扫描线 | `repeating-linear-gradient` 每 4px 一条 2px 暗线，透明度 ≤0.10 | CRT、复古 |
| 暗角 | `radial-gradient` 四周压暗，透明度 ≤0.45 | 几乎所有风格 |
| 水彩晕染 | `feTurbulence` + `feDisplacementMap` 扭曲边缘 | 绘本、柔和 |

**扫描线和暗角必须轻。** 这是最常见的翻车点：透明度给到 0.18 以上，照片会被压得发灰发脏。参考值：扫描线 0.09，暗角 0.42。

质感层必须 `pointer-events: none`，否则会挡住滚动和点击。

---

## 三、结构层

### 3.1 页面结构固定为四段

```
封面（标题 + 时间范围 + 三个统计数字）
  ↓
每月一个章节（月份标题 + 该月入选照片 + 每张一句说明）
  ↓
结尾页（说明台账位置 + 可以追问）
```

**封面必须有真实统计数字。** 候选照片数、入选数、覆盖月份数，全部从筛选结果里取，不要写示例值。数字给错比没有数字更糟。

### 3.2 章节内的版式

三种经过验证的版式：

| 版式 | 结构 | 适用 | 风险 |
|---|---|---|---|
| 横向封面流 | 整屏横向滚动，照片居中放大 | 照片数量少（≤6 张/月） | 需要 scroll-driven 支持 |
| 左右跨页 | 左侧文字、右侧照片网格 | 照片数量中等 | 移动端要改单列 |
| 道具栏网格 | 等分卡片阵列 | 照片数量多（>6 张/月） | 容易显得呆板 |

**留白是最容易做到的高级感。** 章节四周留 7–9vh 纵向、6–7vw 横向。照片不要撑满——留白让照片显得珍贵。

**反例**：照片铺满整个屏幕，没有任何间距，像缩略图墙。

**正例**：照片周围留足空间，照片之间留 2–2.6vw 间距。

### 3.3 视觉焦点

每屏只能有一个焦点。封面是标题，章节是照片，结尾是台账说明。

不要在同一屏里同时放：大标题 + 大数字 + 闪烁提示 + 照片墙。焦点竞争会让读者什么都记不住。

---

## 四、动效层

### 4.1 入场动效必须错峰

同一屏的元素依次出现，不要同时出现。错峰间隔 0.15–0.35 秒。

```css
.card{opacity:0;animation:rise .9s var(--ease) forwards;animation-delay:var(--d,0s)}
.card:nth-child(1){--d:.1s}
.card:nth-child(2){--d:.3s}
.card:nth-child(3){--d:.5s}
```

用 CSS 变量传延迟，不要给每个元素写死 `animation-delay`。这样增删元素时不用重算。

### 4.2 缓动决定性格

| 缓动 | 性格 | 适用 |
|---|---|---|
| `cubic-bezier(.19,1,.22,1)` | 干脆利落、收尾慢 | 3D、现代、仪式感 |
| `cubic-bezier(.22,.61,.36,1)` | 温和舒缓 | 绘本、纸本 |
| `steps(4)` / `steps(5)` | 逐帧、复古 | 像素、复古 |

**像素风必须用 `steps()`，绝对不能用 ease。** 平滑缓动会立刻破坏像素感——像素世界里没有「逐渐」这回事。

### 4.3 动效的两个必需分支

**第一，降级分支。** 用了新特性就必须写 `@supports not` 回退：

```css
@supports not (animation-timeline: view()) {
  .card{transform:none;opacity:1;filter:none;animation:none}
}
```

不写这一段，不支持的浏览器会看到「所有照片同时倾斜虚化」——一个完全坏掉的页面，而不是一个朴素但正常的页面。

**第二，减弱动态分支。** 尊重系统设置：

```css
@media (prefers-reduced-motion: reduce) {
  *{animation:none!important;transition:none!important;opacity:1!important}
}
```

注意要加 `opacity:1!important`。入场动画默认 `opacity:0`，关掉动画后元素会**永远不可见**——这是漏掉这一行的直接后果。

---

## 五、装饰技法库

装饰不是必需的，但用对了能显著提升精致度。用错则显乱。

### 5.1 挖角边框（像素风）

用 `clip-path` 切掉四个角做出阶梯感。关键是**硬投影要用 `filter: drop-shadow` 而不是 `box-shadow`**——`box-shadow` 会被 `clip-path` 裁掉。

```css
.frame{
  clip-path:polygon(var(--px) 0,calc(100% - var(--px)) 0,100% var(--px),
    100% calc(100% - var(--px)),calc(100% - var(--px)) 100%,var(--px) 100%,
    0 calc(100% - var(--px)),0 var(--px));
  filter:drop-shadow(calc(var(--px)*2) calc(var(--px)*2) 0 rgba(0,0,0,.55));
}
```

### 5.2 box-shadow 像素图标

一个 1×1 像素的元素，每个 `box-shadow` 画一个像素，用 `transform: scale()` 放大成像素块。

```css
.ico{width:1px;height:1px;transform:scale(var(--u));transform-origin:top left}
.ico-star{box-shadow:3px 0 var(--gold),2px 1px var(--gold),3px 1px #fff,4px 1px var(--gold)}
```

**两个必踩的坑，见第六节 6.1 和 6.6。**

设计图标的方法：在纸上画 8×8 或 9×8 的点阵，逐行转成 `box-shadow`。同一行的像素合并写，逗号分隔。

### 5.3 纸胶带 / 印章 / 笔触（纸本风）

```css
/* 纸胶带：半透明斜贴在相纸上沿 */
.plate::before{content:"";position:absolute;top:-11px;left:50%;width:86px;height:24px;
  transform:translateX(-50%) rotate(-3deg);background:rgba(201,161,90,.42)}

/* 印章：双层圆环，略微倾斜 */
.seal{width:74px;height:74px;border:2.5px solid var(--accent);border-radius:50%;
  transform:rotate(-8deg);
  box-shadow:inset 0 0 0 4px var(--paper),inset 0 0 0 5.5px var(--accent)}
```

手绘笔触横线用 SVG `<path>` 画一条带弧度的线，再套 `feDisplacementMap` 让边缘不规则：

```html
<svg viewBox="0 0 200 14" preserveAspectRatio="none">
  <path d="M2 8 C40 3, 78 12, 118 6 S182 9, 198 5" stroke="#b9613f"
    stroke-width="3.2" fill="none" stroke-linecap="round" filter="url(#brush)"/>
</svg>
```

### 5.4 逐字揭示（RPG 对话框）

用 `clip-path` 从右向左推进，不依赖字宽，中英文都能用：

```css
.dlg p{animation:type 2.6s steps(26) .6s both}
@keyframes type{from{clip-path:inset(0 100% 0 0)}to{clip-path:inset(0 0 0 0)}}
```

**不要用 `width` + `ch` 单位做逐字效果。** 中文字宽不是 `1ch`，算出来的步数必然错位。

---

## 六、失败模式清单

以下每一条都是真实踩过的坑。写完页面后逐条对照。

### 6.1 `scale()` 传了带单位的值 → 整条声明被丢弃

```css
/* 错：--px 是 4px，scale() 只接受无单位数字 */
.ico{transform:scale(var(--px))}   /* 浏览器直接丢弃，图标退化成 1px 的点 */

/* 对：另设一个无单位变量 */
:root{--px:4px;--u:4}
.ico{transform:scale(var(--u))}
```

后果很隐蔽：CSS 不报错，元素还在，只是完全不生效。**排查方法**：读 `getComputedStyle(el).transform`，如果返回 `none` 而不是 `matrix(...)`，就是声明被丢弃了。

### 6.2 3D 容器缺 `perspective` → 3D 退化成平面

```css
/* 错：没有 perspective，rotateY/translateZ 变成正交投影 */
.cover{position:relative}
.ring{transform-style:preserve-3d}
.ring figure{transform:rotateY(30deg) translateZ(700px)}  /* 看起来是平的一排 */

/* 对：父级必须有 perspective */
.cover{perspective:1400px;perspective-origin:50% 42%}
```

判据：量测多个元素的宽度，如果全部相同说明没有透视；真 3D 应该近大远小。

### 6.3 `image-rendering: pixelated` 对高分辨率照片无效

这是最容易误判的一条。`pixelated` 只影响**缩放时的插值方式**，它不会把 4000×3000 的照片变成马赛克。真实照片本身分辨率远高于显示尺寸，这个属性完全不产生任何像素化效果。

**真正的像素化必须用 SVG 滤镜**：

```html
<filter id="pixel">
  <feFlood x="4" y="4" width="2" height="2" flood-color="#000"/>
  <feComposite width="10" height="10"/>
  <feTile result="grid"/>
  <feComposite in="SourceGraphic" in2="grid" operator="in" result="sampled"/>
  <feMorphology in="sampled" operator="dilate" radius="5" result="blocks"/>
  <feComponentTransfer in="blocks">
    <feFuncR type="discrete" tableValues="0.1 0.3 0.5 0.7 0.9"/>
    <feFuncG type="discrete" tableValues="0.1 0.3 0.5 0.7 0.9"/>
    <feFuncB type="discrete" tableValues="0.15 0.35 0.55 0.75 0.95"/>
  </feComponentTransfer>
</filter>
```

原理：`feFlood` 画一个 2×2 的采样点 → `feTile` 平铺成网格 → `feComposite operator="in"` 只保留落在采样点上的图像 → `feMorphology dilate` 把采样点膨胀回整格 → `feComponentTransfer discrete` 把颜色量化到有限色阶。

调 `feComposite` 的 `width`/`height` 改马赛克粗细，调 `tableValues` 的项数改色阶数。

### 6.4 标题叠太多层 `text-shadow` → 糊成一团

```css
/* 错：9 层描边互相覆盖，字形被吃掉 */
text-shadow:4px 0 #c2,-4px 0 #c2,0 4px #c2,0 -4px #c2,4px 4px #c2,...;

/* 对：像素字只用一层右下硬投影 */
text-shadow:8px 8px 0 #b13e53, 16px 16px 0 #333c57;
```

判据：把标题放大看，如果字形轮廓被阴影填满、笔画之间分不开，就是层数太多。**像素风的字靠「硬」不靠「厚」。**

### 6.5 1px 元素在 flex 容器里被压成 0

```css
/* 错：flex-shrink 默认 1，1px 宽的元素被压没了 */
.hud{display:flex}
.ico{width:1px;height:1px}

/* 对：锁住尺寸 + 外层按图标实际像素尺寸占位 */
.hud{display:flex}
.ico-wrap{width:calc(var(--px)*9);height:calc(var(--px)*8);flex:0 0 auto}
.ico{width:1px;height:1px;flex:0 0 auto}
```

`box-shadow` 画出来的像素不占布局空间，所以必须由外层容器预留位置，否则图标会叠在相邻文字上。

### 6.6 用 `:target` 或 class 切换激活状态 → 纯 CSS 无法触发

```css
/* 错：需要 JS 才能加 .is-active，纯 CSS 页面里永远不生效 */
.card{transform:rotateY(38deg) scale(.82);opacity:.42;filter:blur(2px)}
.card.is-active{transform:none;opacity:1;filter:none}   /* 永远没有元素有这个 class */
```

后果：所有照片都是虚的，没有一张正对镜头。

**正确做法**：用 scroll-driven animation 让位置自动驱动状态。

```css
.card{animation:coverflow linear both;animation-timeline:view(inline)}
@keyframes coverflow{
  0%  {transform:perspective(1600px) rotateY(46deg) scale(.74);opacity:.28}
  50% {transform:perspective(1600px) rotateY(0deg) scale(1);opacity:1}
  100%{transform:perspective(1600px) rotateY(-46deg) scale(.74);opacity:.28}
}
```

### 6.7 遮罩层太重 → 装饰层完全看不见

```css
/* 错：中心不透明度 .82，环被压成几块暗色 */
.cover::after{background:radial-gradient(ellipse at 50% 45%,rgba(7,7,10,.82) 0%,rgba(7,7,10,.28) 55%,transparent 80%)}

/* 对：遮罩范围收紧成小椭圆，只护住文字区 */
.cover::after{background:radial-gradient(ellipse 46% 30% at 50% 44%,rgba(7,7,10,.82) 0%,rgba(7,7,10,.45) 60%,transparent 100%)}
```

判据：如果装饰元素在截图里几乎看不见，说明遮罩太强。装饰层应该「明显可见但不抢焦点」。

### 6.8 滤镜性能：单页照片数控制在 20 张以内

SVG 滤镜（尤其 `feTurbulence` + `feDisplacementMap`）在每张照片上都要跑一遍。单页超过 20 张会明显卡顿。

照片多时优先选不带滤镜的风格（3D 画廊），或只在缩略图上用滤镜。

### 6.9 关掉动画后元素永久不可见

见 4.3。入场动画用 `opacity:0` 起手，`prefers-reduced-motion` 分支里只写 `animation:none` 会让元素永远透明。必须补 `opacity:1!important`。

---

## 七、怎么做出第四种风格

用户要的风格不在三个预设里时，按这个顺序做：

**第一步，把需求翻译成气质词。** 用户说「杂志感」「高级」「可爱」，先对应到：底色明暗、字体气质、质感类型、动效性格。

**第二步，从技法库挑部件。** 气质层挑色板 + 质感，结构层挑版式，动效层挑缓动。

**第三步，先只做封面。** 封面是气质的集中体现。封面看着对了再做章节，封面不对改结构也救不回来。

**第四步，自检。** 用 [style-rubric.md](style-rubric.md) 的量表打分，不达标就改。

**不要做的事**：
- 不要从零设计配色，用现成色板
- 不要发明新的动效机制，复用技法库里的
- 不要在一个页面里混用两种风格的质感（比如纸纹 + 扫描线）
- 不要为了「独特」牺牲可读性

---

## 八、照片永远优先

所有风格都服务于照片本身。遇到取舍时：

1. 照片清晰可辨 > 滤镜效果炫
2. 文字可读 > 氛围浓
3. 留白舒适 > 塞满元素

**滤镜参数给保守值。** 水彩位移 `scale` 超过 16 会让人脸变形；像素马赛克格超过 14px 会认不出是谁。真实照片不是测试用的渐变图，人脸对失真极其敏感。

判断方法：把参数调到「能看出风格」就停，不要调到「效果最明显」。
