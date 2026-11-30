(function(){var D=[["l","xu.html","序"],["l","p001.html","第一回 康无赖馆堂出奇丑 缪文豪京邸著新书"],["l","p002.html","第二回 遇棍徒缪寄萍失书 争山长康有为丧气"],["l","p003.html","第三回 热名场伪圣掇乡科 落孙山公车陈腐策"],["l","p004.html","第四回 余御史割席拒狂生 黠娘儿登轮追荡子"],["l","p005.html","第五回 康学究避债吟劣诗 安御史据情参伪圣"],["l","p006.html","第六回 朱一新论学究渊源 陈千秋夭寿归泉壤"],["l","p007.html","第七回 变宗旨遗书通革党 诈传道踏月涉荒山"],["l","p008.html","第八回 谈圣道即景触风情 为金钱荣归争局董"],["l","p009.html","第九回 据局戳计打康举人 谋官阶巧骗翁师傅"],["l","p010.html","第十回 请举贤翁同龢中计 闻变政清太后惊心"],["l","p011.html","第十一回 革礼垣天子信谗言 乱宫闱妖人陈奏折"],["l","p012.html","第十二回 康长素挟仇谋国后 谭嗣同被骗入京师"],["l","p013.html","第十三回 托革命当面写书函 赚举兵瞒心称密诏"],["l","p014.html","第十四回 陷同党只身逃险地 救危机义士入京津"],["l","p015.html","第十五回 酿党狱陷人罹死罪 赴筵会惧友泄真情"],["l","p016.html","第十六回 戏雏姬失礼相臣家 索密诏逐出东洋境"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
