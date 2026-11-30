(function(){var D=[["g","卷一"],["l","p001.html","第一回 真结义赵大郎托妻寄母"],["l","p002.html","第二回 假肝胆蒋佛哥禅室偷香"],["l","p003.html","第三回 堕烟花杨巧姑现偿夫债"],["g","卷二"],["l","p004.html","第一回 穷秀才十年落魄"],["l","p005.html","第二回 老闺女一念怜才"],["l","p006.html","第三回 贵门生千金报德"],["g","卷三"],["l","p007.html","第一回 石门镇鬼附活人船"],["l","p008.html","第二回 邬法师牒谴酆都狱"],["l","p009.html","第三回 桃花桥巧续鸳鸯偶"],["g","卷四"],["l","p010.html","第一回 谢宾又洞庭遇故"],["l","p011.html","第二回 杜仙珮燕翼传诗"],["l","p012.html","第三回 严协镇幕中赠美"],["g","卷五"],["l","p013.html","第一回 东方白月夜遇花神"],["l","p014.html","第二回 贾琼芳燕钗联凤偶"],["l","p015.html","第三回 老苍头杀身救主翁"],["g","卷六"],["l","p016.html","第一回 僧宝藏尼偶谐云雨梦"],["l","p017.html","第二回 佳人旋施大开方便门"],["l","p018.html","第三回 昭庆埋踪惊遇烧香客"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
