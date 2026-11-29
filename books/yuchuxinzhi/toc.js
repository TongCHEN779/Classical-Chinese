(function(){var D=[["l","xu.html","序跋凡例"],["l","juan01.html","卷一"],["l","juan02.html","卷二"],["l","juan03.html","卷三"],["l","juan04.html","卷四"],["l","juan05.html","卷五"],["l","juan06.html","卷六"],["l","juan07.html","卷七"],["l","juan08.html","卷八"],["l","juan09.html","卷九"],["l","juan10.html","卷十"],["l","juan11.html","卷十一"],["l","juan12.html","卷十二"],["l","juan13.html","卷十三"],["l","juan14.html","卷十四"],["l","juan15.html","卷十五"],["l","juan16.html","卷十六"],["l","juan17.html","卷十七"],["l","juan18.html","卷十八"],["l","juan19.html","卷十九"],["l","juan20.html","卷二十"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
