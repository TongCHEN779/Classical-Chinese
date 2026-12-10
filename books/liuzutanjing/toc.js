(function(){var D=[["l","xu1.html","六祖法宝坛经略序"],["l","xu2.html","坛经序"],["l","p01.html","行由品第一"],["l","p02.html","般若品第二"],["l","p03.html","疑问品第三"],["l","p04.html","定慧品第四"],["l","p05.html","坐禅品第五"],["l","p06.html","忏悔品第六"],["l","p07.html","机缘品第七"],["l","p08.html","顿渐品第八"],["l","p09.html","护法品第九"],["l","p10.html","付嘱品第十"],["l","p11.html","附录"],["l","p12.html","跋"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
