(function(){var D=[["l","p001.html","楔子"],["l","p002.html","第一回 朱侍郎热心旧科举 劳副贡殚力新名词"],["l","p003.html","第二回 老臣效忠但求无过 贫儿得志忘却本来"],["l","p004.html","第三回 满口胡柴訾议前辈 当头棒喝觉悟后生"],["l","p005.html","第四回 遇明师乡儿登第 借京债市侩藏奸"],["l","p006.html","第五回 为鬼为蜮费尽奸谋 时来运来别开生面"],["l","p007.html","第六回 驳控案大令贴千金 撰照会监司误一字"],["l","p008.html","第七回 投来捷径各显神通 弄破机关迭逢鬼蜮"],["l","p009.html","第八回 昧己欺人所如辄阻 贡谀献媚攸往咸宜"],["l","p010.html","第九回 办河工难除积弊 做清官煞费苦心"],["l","p011.html","第十回 得贿赂普庆安澜 罢官职暂习旧学"],["l","p012.html","第十一回 接施主山僧势利 办教案郡守圆通"],["l","p013.html","第十二回 强过继伤心失娇婢 惯荒唐余技作能员"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
