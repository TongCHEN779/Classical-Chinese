(function(){var D=[["l","xu.html","序"],["l","juan01.html","卷一 文上"],["l","juan02.html","卷二 文中"],["l","juan03.html","卷三 文下"],["l","juan04.html","卷四 霸纪上"],["l","juan05.html","卷五 霸纪中"],["l","juan06.html","卷六 霸纪下"],["l","juan07.html","卷七 权议"],["l","juan08.html","卷八 杂说"],["l","juan09.html","卷九 兵权"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
