(function(){var D=[["l","xu1.html","序一"],["l","xu2.html","序二"],["l","juan01.html","卷一（三十四国）"],["l","juan02.html","卷二（三国）"],["l","juan03.html","卷三（八国）"],["l","juan04.html","卷四（十五国）"],["l","juan05.html","卷五（六国）"],["l","juan06.html","卷六（四国）"],["l","juan07.html","卷七（五国）"],["l","juan08.html","卷八（一国）"],["l","juan09.html","卷九（一国）"],["l","juan10.html","卷十（十七国）"],["l","juan11.html","卷十一（二十三国）"],["l","juan12.html","卷十二（二十二国）"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
