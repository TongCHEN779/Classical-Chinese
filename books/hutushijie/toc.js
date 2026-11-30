(function(){var D=[["l","xu.html","序"],["l","p001.html","第一回 移孝作忠伦常大变 量材器使皇路飞腾"],["l","p002.html","第二回 假孝子割股要名 丑新人回头失媚"],["l","p003.html","第三回 虐孤儿晚娘施毒手 招游妓俗吏写闲情"],["l","p004.html","第四回 吕祖阁半仙占祸福 广和居市侩显神通"],["l","p005.html","第五回 暗挑逗歌曲寄相思 真莽撞贪杯失巨款"],["l","p006.html","第六回 裁寿衣借端通内线 论相法顺口托人情"],["l","p007.html","第七回 靠虚火施司务扬威 为干儿宋媒婆出力"],["l","p008.html","第八回 虞子厚探亲东昌府 郭丕基倒楣镇江城"],["l","p009.html","第九回 信鸾仙大府护飞蝗 全蚁命进官乘饿马"],["l","p010.html","第十回 老吏著书官场尽相 高明骂座奴子羞颜"],["l","p011.html","第十一回 覆雨翻云心思刻毒 偷天换日手段高强"],["l","p012.html","第十二回 文章憎命误煞功名 机械存心变生骨肉"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
