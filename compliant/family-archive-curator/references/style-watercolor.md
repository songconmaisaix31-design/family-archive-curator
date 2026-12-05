# 风格模板：水彩绘本

纸本温润 · 左右跨页 · 晕染边缘

适合亲子、童年、纪念册类主题。

**气质**：纸色底 + 赭红强调色 + 楷体，质感来自纸纹、水彩晕染色块和手绘笔触。

**结构**：左右跨页。左侧月份与说明，右侧拍立得式照片网格，照片略微倾斜摆放。

**动效**：温和舒缓（`cubic-bezier(.22,.61,.36,1)`），照片逐张落下。

**照片数量**：单页 ≤ 20 张。`feTurbulence` + `feDisplacementMap` 在每张照片上都要跑一遍，超过会卡顿。

**注意**：位移 `scale` 保持 14 以内。调大虽然晕染更明显，但人脸会变形。

完整可运行的页面代码在下面。**照抄结构，替换数据**：照片路径、说明文字、统计数字、月份标题都换成真实结果。

写完后按 [style-rubric.md](style-rubric.md) 打分自检。

---

## 完整代码

```html
<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>2026 · 水彩绘本</title>
<style>
:root{--paper:#f5efe3;--ink:#3b3229;--soft:#6d6253;--wash:#8fa08e;--accent:#b9613f;--gold:#c9a15a;
--ease:cubic-bezier(.22,.61,.36,1)}
*{margin:0;padding:0;box-sizing:border-box}
html{scroll-behavior:smooth;scroll-snap-type:y mandatory}
body{background:var(--paper);color:var(--ink);overflow-x:hidden;
  font-family:"Kaiti SC","STKaiti","KaiTi","Noto Serif CJK SC","Songti SC",serif}
/* 纸纹：SVG 噪声滤镜，固定层不挡交互 */
body::before{content:"";position:fixed;inset:0;pointer-events:none;z-index:40;opacity:.55;
  background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='320' height='320'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.8' numOctaves='4' seed='11'/><feColorMatrix values='0 0 0 0 .5  0 0 0 0 .42  0 0 0 0 .3  0 0 0 .14 0'/></filter><rect width='100%25' height='100%25' filter='url(%23n)'/></svg>")}
/* 纸边暗角：像真实画纸的受光不均 */
body::after{content:"";position:fixed;inset:0;pointer-events:none;z-index:39;
  background:radial-gradient(ellipse at 50% 45%,transparent 55%,rgba(120,98,70,.16) 100%)}
section{min-height:100vh;scroll-snap-align:start;display:flex;flex-direction:column;
  justify-content:center;align-items:center;padding:9vh 7vw;position:relative}

/* 水彩色块装饰：模糊椭圆做晕染底 */
.blob{position:absolute;border-radius:50%;filter:blur(46px);opacity:.34;pointer-events:none;z-index:0}
.blob.b1{width:44vw;height:44vw;max-width:560px;max-height:560px;background:#d9b79a;top:-8%;left:-10%}
.blob.b2{width:38vw;height:38vw;max-width:480px;max-height:480px;background:#a9bfa8;bottom:-10%;right:-8%}
.blob.b3{width:30vw;height:30vw;max-width:380px;max-height:380px;background:#c9a15a;top:38%;right:12%;opacity:.2}

/* ===== 封面 ===== */
.cover{text-align:center}
.cover .cn{color:var(--accent);letter-spacing:.7em;font-size:1.15rem;position:relative;z-index:2}
.cover h1{font-size:clamp(2.6rem,7vw,5rem);font-weight:400;letter-spacing:.22em;margin:.35em 0 .5em;
  position:relative;z-index:2}
.cover .rule{width:200px;height:14px;margin:0 auto 2.2em;position:relative;z-index:2}
.cover p{color:var(--soft);line-height:2.2;font-size:1.05rem;letter-spacing:.08em;position:relative;z-index:2}
/* 印章：朱红圆形，略微倾斜 */
.seal{display:inline-block;margin-top:2.2em;width:74px;height:74px;border:2.5px solid var(--accent);
  border-radius:50%;color:var(--accent);font-size:.78rem;letter-spacing:.1em;line-height:1.35;
  display:grid;place-items:center;text-align:center;transform:rotate(-8deg);opacity:.82;position:relative;z-index:2;
  box-shadow:inset 0 0 0 4px var(--paper),inset 0 0 0 5.5px var(--accent)}

/* ===== 跨页 ===== */
.spread{display:grid;grid-template-columns:.85fr 1.25fr;gap:6vw;align-items:center;max-width:1420px;width:100%;position:relative;z-index:2}
.month{opacity:0;animation:fadeL 1.1s var(--ease) .1s forwards}
@keyframes fadeL{from{opacity:0;transform:translateX(-30px)}to{opacity:1;transform:none}}
.month .num{font-size:clamp(3.4rem,9vw,7rem);color:var(--accent);line-height:.95;
  font-family:Georgia,"Times New Roman",serif;font-weight:400}
.month .name{font-size:1.4rem;letter-spacing:.5em;color:var(--wash);margin:.5em 0 1.3em}
.month .rule{width:120px;height:10px;margin-bottom:1.4em}
.month p{line-height:2.1;color:var(--soft);font-size:1.05rem}
.month .count{margin-top:1.6em;color:var(--gold);font-size:.88rem;letter-spacing:.2em}

.plates{display:grid;grid-template-columns:repeat(2,1fr);gap:2.6vw}
.plate{position:relative;background:#fffdf8;padding:.75em .75em 2.9em;
  box-shadow:0 10px 28px rgba(59,50,41,.17),0 2px 4px rgba(59,50,41,.1);
  transform:rotate(var(--r,0deg));transition:transform .9s var(--ease),box-shadow .9s;
  opacity:0;animation:drop 1s var(--ease) forwards;animation-delay:var(--d,0s)}
.plate:nth-child(1){--r:-2.4deg;--d:.15s}
.plate:nth-child(2){--r:1.8deg;--d:.35s}
.plate:nth-child(3){--r:1.3deg;--d:.55s}
.plate:nth-child(4){--r:-1.6deg;--d:.75s}
.plate:hover{transform:rotate(0) scale(1.035);box-shadow:0 20px 44px rgba(59,50,41,.25);z-index:5}
@keyframes drop{from{opacity:0;transform:translateY(28px) rotate(var(--r))}to{opacity:1;transform:rotate(var(--r))}}
/* 纸胶带：半透明斜贴 */
.plate::before{content:"";position:absolute;top:-11px;left:50%;width:86px;height:24px;
  transform:translateX(-50%) rotate(var(--t,-3deg));background:rgba(201,161,90,.42);
  box-shadow:0 1px 2px rgba(59,50,41,.14)}
.plate:nth-child(2)::before{--t:4deg;background:rgba(143,160,142,.45)}
.plate:nth-child(3)::before{--t:-5deg;background:rgba(185,97,63,.3)}
.plate img{width:100%;aspect-ratio:4/3;object-fit:cover;display:block;
  /* 水彩滤镜：湍流位移做边缘晕染 + 提亮降饱和，见页首 filter */
  filter:url(#wc)}
.plate figcaption{position:absolute;left:0;right:0;bottom:.85em;text-align:center;
  font-size:.95rem;color:var(--soft);letter-spacing:.06em}
.plate figcaption b{color:var(--accent);font-weight:400;margin-right:.5em;font-family:Georgia,serif;font-size:.85rem}

/* ===== 结尾 ===== */
.finale{text-align:center}
.finale h2{font-weight:400;font-size:2.2rem;letter-spacing:.3em;margin-bottom:.8em;position:relative;z-index:2}
.finale p{color:var(--soft);line-height:2.2;position:relative;z-index:2}
.finale .rule{width:160px;height:12px;margin:0 auto 2em;position:relative;z-index:2}
.finale .stamp{margin-top:2.4em;display:inline-block;padding:.9em 2.2em;border:1.5px solid var(--wash);
  color:var(--soft);font-size:.9rem;letter-spacing:.2em;border-radius:2px;position:relative;z-index:2}

@media(max-width:900px){.spread{grid-template-columns:1fr;gap:4vh}.plates{grid-template-columns:1fr}}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important;opacity:1!important}}
</style></head><body>

<!-- ===== 水彩滤镜：湍流位移做出边缘晕染 + 色彩外溢 + 轻微提亮 =====
     feTurbulence 生成噪声 → feDisplacementMap 用噪声扭曲图像边缘（晕染）
     → feColorMatrix 提亮并略降饱和 → feGaussianBlur 极轻模糊模拟颜料扩散 -->
<svg width="0" height="0" style="position:absolute" aria-hidden="true">
<filter id="wc" x="-6%" y="-6%" width="112%" height="112%" color-interpolation-filters="sRGB">
  <feTurbulence type="fractalNoise" baseFrequency="0.028" numOctaves="4" seed="6" result="noise"/>
  <feDisplacementMap in="SourceGraphic" in2="noise" scale="14" xChannelSelector="R" yChannelSelector="G" result="warped"/>
  <feColorMatrix in="warped" type="matrix"
    values="1.05 0 0 0 .035
            0 1.02 0 0 .03
            0 0 .95 0 .02
            0 0 0 1 0" result="tinted"/>
  <feGaussianBlur in="tinted" stdDeviation=".5"/>
</filter>
<!-- 手绘笔触横线：位移滤镜让直线变成不规则毛边 -->
<filter id="brush" x="-5%" y="-40%" width="110%" height="180%">
  <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed="3" result="n"/>
  <feDisplacementMap in="SourceGraphic" in2="n" scale="3.5" xChannelSelector="R" yChannelSelector="G"/>
</filter>
</svg>

<section class="cover">
  <span class="blob b1"></span><span class="blob b2"></span>
  <div class="cn">二〇二六</div>
  <h1>水彩绘本</h1>
  <svg class="rule" viewBox="0 0 200 14" preserveAspectRatio="none" aria-hidden="true">
    <path d="M2 8 C40 3, 78 12, 118 6 S182 9, 198 5" stroke="#b9613f" stroke-width="3.2"
      fill="none" stroke-linecap="round" filter="url(#brush)" opacity=".75"/></svg>
  <p>从一千二百零四张照片里<br>留下五十张值得记住的</p>
  <div class="seal">家庭<br>影像</div>
</section>

<section class="spread">
  <span class="blob b3"></span>
  <div class="month"><div class="num">03</div><div class="name">三月</div>
    <svg class="rule" viewBox="0 0 120 10" preserveAspectRatio="none" aria-hidden="true">
      <path d="M2 6 C30 2, 60 9, 90 4 S112 7, 118 4" stroke="#8fa08e" stroke-width="3"
        fill="none" stroke-linecap="round" filter="url(#brush)" opacity=".8"/></svg>
    <p>公园野餐，孩子第一次自己爬上滑梯。<br>同一场里还留了野餐垫上的全家合影。</p>
    <div class="count">本月留下 2 张</div></div>
  <div class="plates">
    <figure class="plate"><img src="IMG_0042.jpg" alt="孩子第一次自己爬上滑梯">
      <figcaption><b>03-11</b>爬上滑梯</figcaption></figure>
    <figure class="plate"><img src="IMG_0044.jpg" alt="野餐垫上的全家合影">
      <figcaption><b>03-11</b>全家合影</figcaption></figure>
  </div>
</section>

<section class="spread">
  <span class="blob b1" style="top:auto;bottom:-12%;left:auto;right:-10%"></span>
  <div class="month"><div class="num">07</div><div class="name">七月</div>
    <svg class="rule" viewBox="0 0 120 10" preserveAspectRatio="none" aria-hidden="true">
      <path d="M2 6 C30 2, 60 9, 90 4 S112 7, 118 4" stroke="#8fa08e" stroke-width="3"
        fill="none" stroke-linecap="round" filter="url(#brush)" opacity=".8"/></svg>
    <p>两次海边出行。沙滩上的脚印、傍晚的浪，<br>还有一张被海水打湿后笑得最开的脸。</p>
    <div class="count">本月留下 2 张</div></div>
  <div class="plates">
    <figure class="plate"><img src="IMG_0038.jpg" alt="沙滩上的脚印">
      <figcaption><b>07-07</b>沙滩脚印</figcaption></figure>
    <figure class="plate"><img src="IMG_0041.jpg" alt="被海水打湿后笑得最开的脸">
      <figcaption><b>07-19</b>笑得最开</figcaption></figure>
  </div>
</section>

<section class="finale">
  <span class="blob b2" style="bottom:auto;top:-10%;right:auto;left:-8%"></span>
  <h2>取舍台账</h2>
  <svg class="rule" viewBox="0 0 160 12" preserveAspectRatio="none" aria-hidden="true">
    <path d="M2 7 C34 2, 70 10, 104 5 S146 8, 158 4" stroke="#b9613f" stroke-width="3"
      fill="none" stroke-linecap="round" filter="url(#brush)" opacity=".7"/></svg>
  <p>每一张入选与落选都记下了原因。<br>想知道某张照片为什么没被选中，随时可以问。</p>
  <div class="stamp">全程只读照片库 · 原始照片未被修改</div>
</section>

</body></html>
```

---

## 替换清单

把代码里这些位置换成真实数据：

| 位置 | 换成什么 |
|---|---|
| `<title>` | 本次时间范围，例如「2026 年 · 成长回顾」 |
| `1204` / `50` / `12` | 候选照片数、入选数、覆盖月份数（三个数字必须真实） |
| `2026` / `二〇二六` | 本次时间范围 |
| 章节标题 `03` `三月` | 实际月份 |
| `src="IMG_0042.jpg"` | 前面步骤返回的真实照片路径 |
| `alt="..."` | 照片里实际看到的内容，不要留空 |
| `figcaption` / `.desc` 文字 | 每张照片的一句说明，写法见 [brief-format.md](brief-format.md) |
| 对话框 / 说明段落 | 该月的取舍理由，来自真实筛选结果 |

月份章节按实际覆盖的月份数量增删。三个数字、照片路径、说明文字**任何一项编造都判定为不可交付**。

---

## 硬性约束

- **不引用任何外部资源。** 不使用 CDN、远程字体、远程脚本或样式库。页面断网必须能正常显示。
- **不使用 JavaScript。** 动画全部用 CSS 实现。不写 `<script>` 标签，不写内联事件属性。
- **不内嵌照片数据。** 用相对路径引用照片文件，不把照片转成 base64。
- **不写第三方库名。** 不出现 three.js、p5.js、GSAP、reveal.js 等库名。

这些约束来自平台对安装包与运行时的安全要求。从外部地址加载脚本或库属于禁止行为。
