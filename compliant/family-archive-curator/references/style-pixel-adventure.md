# 风格模板：像素冒险

复古游戏 · 道具栏网格 · RPG 对话框

适合游戏风格、活泼有趣的场景。

**气质**：SWEETIE-16 限定色板 + 等宽字体 + 抖动点阵底纹，质感来自扫描线与硬投影。

**结构**：道具栏网格。每张照片是一张带编号的道具卡，配 HUD 状态条和 RPG 对话框式说明。

**动效**：逐帧感（`steps()`），卡片逐张弹出，对话框逐字揭示。

**照片数量**：单月 ≤ 6 张。网格布局照片太多会显得呆板。

**注意**：真实像素化必须用 SVG 马赛克滤镜，`image-rendering: pixelated` 对高分辨率照片完全无效。原理见 [design-craft.md](design-craft.md) 第 6.3 节。

完整可运行的页面代码在下面。**照抄结构，替换数据**：照片路径、说明文字、统计数字、月份标题都换成真实结果。

写完后按 [style-rubric.md](style-rubric.md) 打分自检。

---

## 完整代码

```html
<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>2026 · 像素冒险</title>
<style>
/* ===== SWEETIE-16 调色板（TIC-80 官方 16 色，全页只用这些）===== */
:root{
--c0:#1a1c2c;--c1:#5d275d;--c2:#b13e53;--c3:#ef7d57;--c4:#ffcd75;
--c5:#a7f070;--c6:#38b764;--c7:#257179;--c8:#29366f;--c9:#3b5dc9;
--c10:#41a6f6;--c11:#73eff7;--c12:#f4f4f4;--c13:#94b0c2;--c14:#566c86;--c15:#333c57;
--px:4px;            /* 像素单位：所有尺寸都是它的整数倍 */
--u:4;               /* 无单位倍率：scale() 只接受数字，不能用带单位的值 */
--dark:var(--c0);--panel:var(--c8);--line:var(--c12);
--font:"Courier New","Cascadia Mono",Consolas,"Noto Sans Mono CJK SC","Microsoft YaHei",monospace;
}
*{margin:0;padding:0;box-sizing:border-box}
html{scroll-behavior:smooth;scroll-snap-type:y mandatory}
body{background:var(--c0);color:var(--c12);font-family:var(--font);overflow-x:hidden;
  /* 抖动（dithering）棋盘底纹：不用渐变，用像素点阵过渡 */
  background-image:repeating-conic-gradient(var(--c0) 0% 25%,#20243a 0% 50%);
  background-size:8px 8px;line-height:1.6}
/* CRT 扫描线 + 暗角，pointer-events:none 不挡交互 */
body::after{content:"";position:fixed;inset:0;pointer-events:none;z-index:50;
  background:repeating-linear-gradient(0deg,rgba(0,0,0,.09) 0 2px,transparent 2px 4px),
             radial-gradient(ellipse at center,transparent 68%,rgba(0,0,0,.42) 100%)}
section{min-height:100vh;scroll-snap-align:start;display:flex;flex-direction:column;
  justify-content:center;align-items:center;padding:calc(var(--px)*12) 6vw;position:relative}

/* ===== 像素挖角框：clip-path 切角 + drop-shadow 硬投影（clip 后仍生效）===== */
.frame{position:relative;background:var(--panel);
  clip-path:polygon(var(--px) 0,calc(100% - var(--px)) 0,100% var(--px),
    100% calc(100% - var(--px)),calc(100% - var(--px)) 100%,var(--px) 100%,
    0 calc(100% - var(--px)),0 var(--px));
  box-shadow:inset calc(var(--px)*-1) calc(var(--px)*-1) 0 0 rgba(0,0,0,.35),
             inset var(--px) var(--px) 0 0 rgba(255,255,255,.12);
  filter:drop-shadow(calc(var(--px)*2) calc(var(--px)*2) 0 rgba(0,0,0,.55))}

/* ===== 封面：标题画面 ===== */
.cover{text-align:center}
.cover .logo{font-size:clamp(2.2rem,6.5vw,4.4rem);font-weight:900;letter-spacing:.1em;color:var(--c4);
  line-height:1.15;
  /* 像素硬描边：四向偏移各 4px，无模糊 */
  text-shadow:calc(var(--px)*2) calc(var(--px)*2) 0 var(--c2),
              calc(var(--px)*4) calc(var(--px)*4) 0 var(--c15)}
.cover .sub{color:var(--c5);letter-spacing:.5em;font-size:.95rem;margin-top:1.4em}
.cover .sub::before{content:"◆ ";color:var(--c3)}
.cover .sub::after{content:" ◆";color:var(--c3)}
.press{margin-top:2em;color:var(--c12);letter-spacing:.35em;font-size:.9rem;
  animation:blink 1.1s steps(1) infinite}
@keyframes blink{50%{opacity:0}}

/* HUD 状态条：血条式分段格 */
.hud{display:flex;gap:calc(var(--px)*4);justify-content:center;margin-top:2em;flex-wrap:wrap}
.hud .item{display:flex;align-items:center;gap:calc(var(--px)*2);padding:calc(var(--px)*2) calc(var(--px)*4)}
.hud .item b{color:var(--c4);font-size:1.25rem;font-weight:900;letter-spacing:.05em}
.hud .item span{color:var(--c13);font-size:.78rem;letter-spacing:.2em}
.bar{display:flex;gap:2px}
.bar i{width:var(--px);height:calc(var(--px)*3);background:var(--c2)}
.bar i.off{background:var(--c15)}

/* ===== 关卡章节 ===== */
.stage{width:100%;max-width:1240px}
.stage-head{display:flex;align-items:center;justify-content:space-between;gap:calc(var(--px)*4);
  margin-bottom:calc(var(--px)*6);flex-wrap:wrap}
.stage-tag{display:inline-flex;align-items:center;gap:calc(var(--px)*2);
  background:var(--c2);color:var(--c0);padding:var(--px) calc(var(--px)*3);
  font-size:.78rem;font-weight:900;letter-spacing:.25em;
  box-shadow:inset calc(var(--px)*-1) calc(var(--px)*-1) 0 0 rgba(0,0,0,.3)}
.stage-title{font-size:clamp(1.5rem,3.4vw,2.2rem);font-weight:900;color:var(--c4);letter-spacing:.12em;
  text-shadow:calc(var(--px)*2) calc(var(--px)*2) 0 var(--c2)}
/* 关卡进度点 */
.progress{display:flex;gap:var(--px);align-items:center}
.progress i{width:calc(var(--px)*4);height:calc(var(--px)*4);background:var(--c15);
  box-shadow:inset calc(var(--px)*-1) calc(var(--px)*-1) 0 0 rgba(0,0,0,.4)}
.progress i.done{background:var(--c6)}
.progress i.now{background:var(--c4);animation:blink 1s steps(1) infinite}

/* 道具栏式照片卡 */
.slots{display:grid;grid-template-columns:repeat(3,1fr);gap:calc(var(--px)*5)}
.slot{padding:calc(var(--px)*3);display:flex;flex-direction:column;
  opacity:0;animation:pop .45s steps(5) forwards;animation-delay:var(--d,0s)}
.slot:nth-child(1){--d:.1s}.slot:nth-child(2){--d:.3s}.slot:nth-child(3){--d:.5s}
@keyframes pop{from{opacity:0;transform:translateY(calc(var(--px)*4))}to{opacity:1;transform:none}}
.slot:hover{transform:translate(calc(var(--px)*-1),calc(var(--px)*-1))}
.slot .no{display:flex;justify-content:space-between;align-items:center;
  color:var(--c4);font-size:.72rem;font-weight:900;letter-spacing:.2em;margin-bottom:calc(var(--px)*2)}
.slot .no .coin{color:var(--c4)}
.slot img{width:100%;aspect-ratio:4/3;object-fit:cover;display:block;
  /* 真实像素化：SVG 马赛克 + 色阶量化，见页首 filter */
  filter:url(#pixel);image-rendering:pixelated;
  border:var(--px) solid var(--c0)}
.slot .desc{margin-top:calc(var(--px)*3);font-size:.9rem;line-height:1.7;color:var(--c12)}
.slot .desc::before{content:"▶ ";color:var(--c3)}

/* RPG 对话框：逐字揭示（clip-path 推进，不依赖字宽） */
.dlg{max-width:820px;margin:calc(var(--px)*8) auto 0;padding:calc(var(--px)*5) calc(var(--px)*6);
  position:relative}
.dlg .who{display:inline-block;background:var(--c4);color:var(--c0);font-size:.72rem;font-weight:900;
  letter-spacing:.25em;padding:var(--px) calc(var(--px)*3);margin-bottom:calc(var(--px)*3)}
.dlg p{font-size:1rem;line-height:1.95;
  animation:type 2.6s steps(26) .6s both}
@keyframes type{from{clip-path:inset(0 100% 0 0)}to{clip-path:inset(0 0 0 0)}}
.dlg::after{content:"";position:absolute;right:calc(var(--px)*5);bottom:calc(var(--px)*4);
  width:0;height:0;border-left:calc(var(--px)*2) solid transparent;
  border-right:calc(var(--px)*2) solid transparent;border-top:calc(var(--px)*3) solid var(--c4);
  animation:blink 1s steps(1) infinite}

/* ===== 结尾：存档点 ===== */
.finale{text-align:center}
.finale h2{font-size:clamp(1.7rem,3.8vw,2.4rem);font-weight:900;color:var(--c4);letter-spacing:.2em;
  text-shadow:calc(var(--px)*2) calc(var(--px)*2) 0 var(--c15);margin:calc(var(--px)*4) 0 calc(var(--px)*5)}
.finale p{line-height:2.1;color:var(--c13);max-width:34em;margin:0 auto}
.finale .save{display:inline-block;margin-top:calc(var(--px)*6);padding:calc(var(--px)*3) calc(var(--px)*6);
  color:var(--c5);font-size:.85rem;letter-spacing:.3em}

/* box-shadow 像素图标：1px 元素 + scale 放大，每个 box-shadow 是一个像素。
   外层 wrap 按图标像素尺寸 × --px 预留空间，否则 1px 宽的元素不占位 */
.ico-wrap{width:calc(var(--px)*9);height:calc(var(--px)*8);flex:0 0 auto;display:block}
.ico{width:1px;height:1px;flex:0 0 auto;display:block;transform:scale(var(--u));transform-origin:top left}
.ico-heart{box-shadow:1px 0 var(--c2),2px 0 var(--c2),6px 0 var(--c2),7px 0 var(--c2),
  0 1px var(--c2),1px 1px var(--c12),2px 1px var(--c2),3px 1px var(--c2),5px 1px var(--c2),6px 1px var(--c2),7px 1px var(--c2),8px 1px var(--c2),
  0 2px var(--c2),1px 2px var(--c2),2px 2px var(--c2),3px 2px var(--c2),4px 2px var(--c2),5px 2px var(--c2),6px 2px var(--c2),7px 2px var(--c2),8px 2px var(--c2),
  0 3px var(--c2),1px 3px var(--c2),2px 3px var(--c2),3px 3px var(--c2),4px 3px var(--c2),5px 3px var(--c2),6px 3px var(--c2),7px 3px var(--c2),8px 3px var(--c2),
  1px 4px var(--c2),2px 4px var(--c2),3px 4px var(--c2),4px 4px var(--c2),5px 4px var(--c2),6px 4px var(--c2),7px 4px var(--c2),
  2px 5px var(--c2),3px 5px var(--c2),4px 5px var(--c2),5px 5px var(--c2),6px 5px var(--c2),
  3px 6px var(--c2),4px 6px var(--c2),5px 6px var(--c2),
  4px 7px var(--c2)}
.ico-coin{box-shadow:2px 0 var(--c4),3px 0 var(--c4),4px 0 var(--c4),5px 0 var(--c4),
  1px 1px var(--c4),2px 1px var(--c4),3px 1px var(--c12),4px 1px var(--c4),5px 1px var(--c4),6px 1px var(--c4),
  0 2px var(--c4),1px 2px var(--c4),2px 2px var(--c4),3px 2px var(--c12),4px 2px var(--c4),5px 2px var(--c4),6px 2px var(--c4),7px 2px var(--c4),
  0 3px var(--c4),1px 3px var(--c4),2px 3px var(--c4),3px 3px var(--c12),4px 3px var(--c4),5px 3px var(--c4),6px 3px var(--c4),7px 3px var(--c4),
  0 4px var(--c4),1px 4px var(--c4),2px 4px var(--c4),3px 4px var(--c12),4px 4px var(--c4),5px 4px var(--c4),6px 4px var(--c4),7px 4px var(--c4),
  1px 5px var(--c4),2px 5px var(--c4),3px 5px var(--c3),4px 5px var(--c4),5px 5px var(--c4),6px 5px var(--c4),
  2px 6px var(--c3),3px 6px var(--c3),4px 6px var(--c3),5px 6px var(--c3),
  1px 6px var(--c4),6px 6px var(--c4)}
.ico-star{box-shadow:3px 0 var(--c4),2px 1px var(--c4),3px 1px var(--c12),4px 1px var(--c4),
  1px 2px var(--c4),2px 2px var(--c4),3px 2px var(--c4),4px 2px var(--c4),5px 2px var(--c4),
  0 3px var(--c4),1px 3px var(--c4),2px 3px var(--c4),3px 3px var(--c4),4px 3px var(--c4),5px 3px var(--c4),6px 3px var(--c4),
  1px 4px var(--c4),2px 4px var(--c4),3px 4px var(--c4),4px 4px var(--c4),5px 4px var(--c4),
  2px 5px var(--c4),3px 5px var(--c4),4px 5px var(--c4),
  1px 6px var(--c4),5px 6px var(--c4)}

@media(max-width:900px){.slots{grid-template-columns:1fr}.stage-head{justify-content:center}}
/* 尊重系统减弱动态偏好 */
@media(prefers-reduced-motion:reduce){*{animation:none!important;opacity:1!important}}
</style></head><body>

<!-- ===== 真实像素化滤镜：马赛克采样 + 色阶量化 =====
     feFlood 画一个 2x2 采样点 → feTile 平铺成网格 → feComposite 取交得到采样后的点
     → feMorphology 膨胀还原成整格 → feComponentTransfer 离散化到 5 级色阶 -->
<svg width="0" height="0" style="position:absolute" aria-hidden="true">
<filter id="pixel" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB">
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
</svg>

<section class="cover">
  <div class="sub">STAGE 2026</div>
  <h1 class="logo">像素冒险</h1>
  <div class="hud">
    <div class="item frame"><span class="ico-wrap"><span class="ico ico-coin"></span></span><span>照片</span><b>1204</b></div>
    <div class="item frame"><span class="ico-wrap"><span class="ico ico-star"></span></span><span>入选</span><b>50</b></div>
    <div class="item frame"><span class="ico-wrap"><span class="ico ico-heart"></span></span><span>月份</span><b>12</b></div>
  </div>
  <div class="press">▼ PRESS START ▼</div>
</section>

<section>
 <div class="stage">
  <div class="stage-head">
    <div>
      <span class="stage-tag">STAGE 03</span>
      <h2 class="stage-title" style="margin-top:calc(var(--px)*3)">三月 · 公园野餐</h2>
    </div>
    <div class="progress" aria-label="关卡进度">
      <i class="done"></i><i class="done"></i><i class="now"></i><i></i><i></i><i></i>
      <i></i><i></i><i></i><i></i><i></i><i></i>
    </div>
  </div>
  <div class="slots">
    <div class="slot frame"><div class="no"><span>NO.01</span><span class="coin">★★★</span></div>
      <img src="IMG_0042.jpg" alt="孩子第一次自己爬上滑梯">
      <div class="desc">孩子第一次自己爬上滑梯</div></div>
    <div class="slot frame"><div class="no"><span>NO.02</span><span class="coin">★★</span></div>
      <img src="IMG_0044.jpg" alt="野餐垫上的全家合影">
      <div class="desc">野餐垫上的全家合影</div></div>
    <div class="slot frame"><div class="no"><span>NO.03</span><span class="coin">★</span></div>
      <img src="IMG_0045.jpg" alt="外婆生日，桌上摆着蛋糕">
      <div class="desc">外婆生日，桌上摆着蛋糕</div></div>
  </div>
  <div class="dlg frame">
    <div class="who">▶ 策展人</div>
    <p>这个月留了三张。滑梯那张是孩子第一次自己爬上去的，野餐垫上那张是全家唯一一张合影。</p>
  </div>
 </div>
</section>

<section>
 <div class="stage">
  <div class="stage-head">
    <div>
      <span class="stage-tag">STAGE 07</span>
      <h2 class="stage-title" style="margin-top:calc(var(--px)*3)">七月 · 两次海边</h2>
    </div>
    <div class="progress" aria-label="关卡进度">
      <i class="done"></i><i class="done"></i><i class="done"></i><i class="done"></i><i class="done"></i><i class="done"></i>
      <i class="now"></i><i></i><i></i><i></i><i></i><i></i>
    </div>
  </div>
  <div class="slots">
    <div class="slot frame"><div class="no"><span>NO.01</span><span class="coin">★★★</span></div>
      <img src="IMG_0038.jpg" alt="沙滩上的脚印">
      <div class="desc">沙滩上的脚印</div></div>
    <div class="slot frame"><div class="no"><span>NO.02</span><span class="coin">★★</span></div>
      <img src="IMG_0040.jpg" alt="傍晚的浪">
      <div class="desc">傍晚的浪</div></div>
    <div class="slot frame"><div class="no"><span>NO.03</span><span class="coin">★★</span></div>
      <img src="IMG_0041.jpg" alt="被海水打湿后笑得最开的脸">
      <div class="desc">被海水打湿后笑得最开的脸</div></div>
  </div>
  <div class="dlg frame">
    <div class="who">▶ 策展人</div>
    <p>两次海边出行各留了一张代表。最后那张是孩子被海水打湿后笑得最开的一次，快门按得晚了半秒。</p>
  </div>
 </div>
</section>

<section class="finale">
  <span class="ico-wrap"><span class="ico ico-star"></span></span>
  <h2>取舍台账</h2>
  <p>每一张入选与落选都记下了原因。<br>想知道某张照片为什么没被选中，随时可以问。</p>
  <div class="save frame">◆ SAVE COMPLETE ◆</div>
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
