(function(){var D=[["l","p001.html","卷一 第一回 真结义赵大郎托妻寄母"],["l","p002.html","卷一 第二回 假肝胆蒋佛哥禅室偷香"],["l","p003.html","卷一 第三回 堕烟花杨巧姑现偿夫债"],["l","p004.html","卷二 第一回 穷秀才十年落魄"],["l","p005.html","卷二 第二回 老闺女一念怜才"],["l","p006.html","卷二 第三回 贵门生千金报德"],["l","p007.html","卷三 第一回 石门镇鬼附活人船"],["l","p008.html","卷三 第二回 邬法师牒谴酆都狱"],["l","p009.html","卷三 第三回 桃花桥巧续鸳鸯偶"],["l","p010.html","卷四 第一回 谢宾又洞庭遇故"],["l","p011.html","卷四 第二回 杜仙珮燕翼传诗"],["l","p012.html","卷四 第三回 严协镇幕中赠美"],["l","p013.html","卷五 第一回 东方白月夜遇花神"],["l","p014.html","卷五 第二回 贾琼芳燕钗联凤偶"],["l","p015.html","卷五 第三回 老苍头杀身救主翁"],["l","p016.html","卷六 第一回 僧宝藏尼偶谐云雨梦"],["l","p017.html","卷六 第二回 佳人旋施大开方便门"],["l","p018.html","卷六 第三回 昭庆埋踪惊遇烧香客"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
