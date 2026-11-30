(function(){var D=[["l","yanyan.html","例言"],["l","p001.html","陶伷妖梦记"],["l","p002.html","和尚桥记"],["l","p003.html","段倩卿传"],["l","p004.html","蕊珠宫仙史小引"],["l","p005.html","双龙钏铭并序"],["l","p006.html","欢喜佛传"],["l","p007.html","书袁痴恶作剧"],["l","p008.html","大虫"],["l","p009.html","记河间先生语"],["l","p010.html","心影说"],["l","p011.html","记鬼"],["l","p012.html","陆心亭祠记"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
