(function(){var D=[["l","p01.html","释诂第一"],["l","p02.html","释言第二"],["l","p03.html","释训第三"],["l","p04.html","释亲第四"],["l","p05.html","释宫第五"],["l","p06.html","释器第六"],["l","p07.html","释乐第七"],["l","p08.html","释天第八"],["l","p09.html","释地第九"],["l","p10.html","释丘第十"],["l","p11.html","释山第十一"],["l","p12.html","释水第十二"],["l","p13.html","释草第十三"],["l","p14.html","释木第十四"],["l","p15.html","释蟲第十五"],["l","p16.html","释鱼第十六"],["l","p17.html","释鸟第十七"],["l","p18.html","释兽第十八"],["l","p19.html","释畜第十九"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
