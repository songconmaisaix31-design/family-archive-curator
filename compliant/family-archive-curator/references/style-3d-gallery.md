# 风格模板：3D 封面流画廊

深色仪式感 · 横向封面流 · 透视旋转

适合年度回顾、强调仪式感的场景。

**气质**：暗调底色 + 暖金强调色 + 衬线字体，质感来自暗角与投影。

**结构**：横向封面流。照片横向滚动时呈现透视旋转，中间那张正对镜头，两侧向内倾斜并虚化。

**动效**：干脆利落（`cubic-bezier(.19,1,.22,1)`），封面照片环缓慢自转。

**照片数量**：单月 ≤ 6 张。超过 6 张横向滚动会变得很长。

**性能**：不使用 SVG 滤镜，照片多时优先选这个风格。

完整可运行的页面代码在下面。**照抄结构，替换数据**：照片路径、说明文字、统计数字、月份标题都换成真实结果。

写完后按 [style-rubric.md](style-rubric.md) 打分自检。

---

## 完整代码

```html
<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>2026 · 3D 画廊</title>
<style>
:root{--bg:#07070a;--fg:#f2efe9;--muted:#8b8578;--accent:#e0a458;--line:rgba(224,164,88,.28);
--ease:cubic-bezier(.19,1,.22,1)}
*{margin:0;padding:0;box-sizing:border-box}
html{scroll-behavior:smooth;scroll-snap-type:y mandatory}
body{background:var(--bg);color:var(--fg);overflow-x:hidden;
  font-family:"Songti SC","Noto Serif CJK SC","Source Han Serif SC",Georgia,serif}
/* 暗角聚焦：视线自然落到中心 */
body::before{content:"";position:fixed;inset:0;pointer-events:none;z-index:1;
  background:radial-gradient(ellipse at 50% 45%,transparent 42%,rgba(0,0,0,.72) 100%)}
section{min-height:100vh;scroll-snap-align:start;display:flex;flex-direction:column;
  justify-content:center;align-items:center;padding:7vh 0;position:relative;z-index:2}

/* ===== 封面 ===== */
.cover{text-align:center;padding:8vh 6vw;overflow:hidden;perspective:1400px;perspective-origin:50% 42%}
.cover .year{color:var(--accent);letter-spacing:.7em;font-size:1.05rem;position:relative;z-index:3}
.cover h1{font-size:clamp(2.6rem,8vw,5.6rem);font-weight:300;letter-spacing:.24em;
  margin:.25em 0 .5em;position:relative;z-index:3;
  text-shadow:0 0 60px rgba(224,164,88,.28)}
.cover .stats{display:flex;gap:4em;justify-content:center;margin-top:2.4em;flex-wrap:wrap;position:relative;z-index:3}
.cover .stats b{display:block;font-size:2.8rem;font-weight:300;color:var(--accent);
  font-family:Georgia,serif;font-variant-numeric:tabular-nums}
.cover .stats span{font-size:.8rem;color:var(--muted);letter-spacing:.25em}
/* 封面 3D 照片环：纯 CSS 圆柱排布，缓慢自转 */
.ring{position:absolute;left:50%;top:56%;width:0;height:0;transform-style:preserve-3d;
  animation:spin 90s linear infinite;opacity:.9}
.ring figure{position:absolute;width:240px;height:180px;left:-120px;top:-90px;
  transform:rotateY(calc(var(--i)*30deg)) translateZ(700px);overflow:hidden;border-radius:3px}
.ring img{width:100%;height:100%;object-fit:cover;display:block;filter:saturate(.85) brightness(.9)}
@keyframes spin{from{transform:rotateX(-16deg) rotateY(0)}
  to{transform:rotateX(-16deg) rotateY(-360deg)}}
.cover::after{content:"";position:absolute;inset:0;z-index:2;
  background:radial-gradient(ellipse 46% 30% at 50% 44%,rgba(7,7,10,.82) 0%,rgba(7,7,10,.45) 60%,transparent 100%)}
.hint{position:absolute;bottom:3.5vh;left:50%;transform:translateX(-50%);color:var(--muted);
  font-size:.78rem;letter-spacing:.3em;z-index:4}
.hint::after{content:"";display:block;width:1px;height:26px;margin:.7em auto 0;
  background:linear-gradient(var(--accent),transparent);animation:drop 2s var(--ease) infinite}
@keyframes drop{0%{transform:scaleY(0);transform-origin:top}55%{transform:scaleY(1);transform-origin:top}
  56%{transform-origin:bottom}100%{transform:scaleY(0);transform-origin:bottom}}

/* ===== 章节 ===== */
.head{text-align:center;margin-bottom:4vh}
.head .num{font-size:clamp(2.6rem,6vw,4.6rem);font-weight:300;color:var(--accent);line-height:1;
  font-family:Georgia,serif}
.head .name{letter-spacing:.6em;color:var(--muted);margin-top:.6em;font-size:1.05rem}
.head .sub{color:var(--muted);font-size:.85rem;letter-spacing:.25em;margin-top:.9em}
.head .sub i{display:inline-block;width:28px;height:1px;background:var(--line);vertical-align:middle;margin:0 .8em}

/* 封面流：每张卡片的 rotateY 由它与视口中心的距离决定（scroll-driven，纯 CSS） */
.stage{display:flex;gap:2.4vw;overflow-x:auto;scroll-snap-type:x mandatory;
  padding:5vh 34vw;scrollbar-width:none;perspective:1600px}
.stage::-webkit-scrollbar{display:none}
.card{flex:0 0 auto;width:min(52vw,600px);scroll-snap-align:center;transform-style:preserve-3d;
  animation:coverflow linear both;animation-timeline:view(inline)}
@keyframes coverflow{
  0%   {transform:perspective(1600px) rotateY(46deg) scale(.74);opacity:.28;filter:blur(3px) saturate(.55)}
  28%  {transform:perspective(1600px) rotateY(22deg) scale(.9);opacity:.72;filter:blur(.6px) saturate(.85)}
  50%  {transform:perspective(1600px) rotateY(0deg) scale(1);opacity:1;filter:none}
  72%  {transform:perspective(1600px) rotateY(-22deg) scale(.9);opacity:.72;filter:blur(.6px) saturate(.85)}
  100% {transform:perspective(1600px) rotateY(-46deg) scale(.74);opacity:.28;filter:blur(3px) saturate(.55)}
}
/* 相框：细边 + 内侧压暗 + 顶部反光 */
.card .ph{position:relative;border-radius:4px;overflow:hidden;
  box-shadow:0 30px 80px rgba(0,0,0,.75),0 0 0 1px rgba(255,255,255,.07)}
.card .ph::after{content:"";position:absolute;inset:0;pointer-events:none;
  background:linear-gradient(115deg,rgba(255,255,255,.14) 0%,transparent 32%,transparent 70%,rgba(0,0,0,.3) 100%)}
.card img{width:100%;aspect-ratio:4/3;object-fit:cover;display:block}
.card figcaption{margin-top:1.3em;text-align:center}
.card figcaption small{display:block;color:var(--accent);letter-spacing:.3em;margin-bottom:.4em;font-size:.8rem;
  font-family:Georgia,serif}
.card figcaption span{color:#d6d0c2;font-size:1rem;line-height:1.7}
/* 章节进度：细线刻度，当前位高亮 */
.ticks{display:flex;gap:6px;justify-content:center;margin-top:3vh}
.ticks i{width:22px;height:2px;background:rgba(255,255,255,.14)}
.ticks i.on{background:var(--accent)}

/* ===== 结尾 ===== */
.finale{text-align:center;padding:8vh 6vw}
.finale .mark{color:var(--accent);font-size:1.4rem;letter-spacing:.5em;margin-bottom:1.2em}
.finale h2{font-weight:300;font-size:clamp(1.8rem,4vw,2.8rem);letter-spacing:.3em;margin-bottom:.8em}
.finale p{color:var(--muted);line-height:2.1;max-width:36em;margin:0 auto}
.finale .note{margin-top:2.4em;display:inline-block;padding:1.1em 2.4em;border:1px solid var(--line);
  color:#cfc9bb;font-size:.9rem;letter-spacing:.15em;border-radius:2px}

/* 降级：不支持 scroll-driven 时静态居中，避免所有卡片同时倾斜虚化 */
@supports not (animation-timeline:view()){
  .card{transform:none;opacity:1;filter:none;animation:none}
  .stage{padding:5vh 12vw}
}
@media(max-width:900px){.card{width:70vw}.stage{padding:5vh 16vw}.ring figure{width:130px;height:98px;left:-65px;top:-49px;transform:rotateY(calc(var(--i)*30deg)) translateZ(300px)}}
@media(prefers-reduced-motion:reduce){.card,.ring,.hint::after{animation:none;transform:none;opacity:1;filter:none}}
</style></head><body>

<section class="cover">
  <div class="ring" aria-hidden="true">
    <figure style="--i:0"><img src="IMG_0042.jpg" alt=""></figure>
    <figure style="--i:1"><img src="IMG_0044.jpg" alt=""></figure>
    <figure style="--i:2"><img src="IMG_0045.jpg" alt=""></figure>
    <figure style="--i:3"><img src="IMG_0038.jpg" alt=""></figure>
    <figure style="--i:4"><img src="IMG_0040.jpg" alt=""></figure>
    <figure style="--i:5"><img src="IMG_0041.jpg" alt=""></figure>
    <figure style="--i:6"><img src="IMG_0042.jpg" alt=""></figure>
    <figure style="--i:7"><img src="IMG_0044.jpg" alt=""></figure>
    <figure style="--i:8"><img src="IMG_0045.jpg" alt=""></figure>
    <figure style="--i:9"><img src="IMG_0038.jpg" alt=""></figure>
    <figure style="--i:10"><img src="IMG_0040.jpg" alt=""></figure>
    <figure style="--i:11"><img src="IMG_0041.jpg" alt=""></figure>
  </div>
  <div class="year">2026</div>
  <h1>年度画廊</h1>
  <div class="stats">
    <div><b>1204</b><span>张照片</span></div>
    <div><b>50</b><span>张留下</span></div>
    <div><b>12</b><span>个月</span></div>
  </div>
  <div class="hint">向下滚动</div>
</section>

<section>
  <div class="head"><div class="num">03</div><div class="name">三月</div>
    <div class="sub"><i></i>公园野餐<i></i></div></div>
  <div class="stage">
    <figure class="card"><div class="ph"><img src="IMG_0042.jpg" alt="公园野餐，孩子第一次自己爬上滑梯"></div>
      <figcaption><small>03-11</small><span>公园野餐，孩子第一次自己爬上滑梯</span></figcaption></figure>
    <figure class="card"><div class="ph"><img src="IMG_0044.jpg" alt="野餐垫上的全家合影"></div>
      <figcaption><small>03-11</small><span>野餐垫上的全家合影</span></figcaption></figure>
    <figure class="card"><div class="ph"><img src="IMG_0045.jpg" alt="外婆生日，桌上摆着蛋糕"></div>
      <figcaption><small>03-11</small><span>外婆生日，桌上摆着蛋糕</span></figcaption></figure>
  </div>
  <div class="ticks"><i class="on"></i><i></i><i></i></div>
  <div class="hint">横向拖动</div>
</section>

<section>
  <div class="head"><div class="num">07</div><div class="name">七月</div>
    <div class="sub"><i></i>两次海边<i></i></div></div>
  <div class="stage">
    <figure class="card"><div class="ph"><img src="IMG_0038.jpg" alt="沙滩上的脚印"></div>
      <figcaption><small>07-07</small><span>沙滩上的脚印</span></figcaption></figure>
    <figure class="card"><div class="ph"><img src="IMG_0040.jpg" alt="傍晚的浪"></div>
      <figcaption><small>07-07</small><span>傍晚的浪</span></figcaption></figure>
    <figure class="card"><div class="ph"><img src="IMG_0041.jpg" alt="被海水打湿后笑得最开的脸"></div>
      <figcaption><small>07-19</small><span>被海水打湿后笑得最开的脸</span></figcaption></figure>
  </div>
  <div class="ticks"><i class="on"></i><i></i><i></i></div>
  <div class="hint">横向拖动</div>
</section>

<section class="finale">
  <div class="mark">◆</div>
  <h2>取舍台账</h2>
  <p>每一张入选与落选都记下了原因。<br>想知道某张照片为什么没被选中，随时可以问。</p>
  <div class="note">全程只读照片库 · 原始照片未被修改</div>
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
