(function(){var D=[["l","zixu.html","自序"],["l","xu.html","序一"],["l","xu2.html","序二"],["l","xu3.html","序三"],["l","xu4.html","序四"],["l","xu5.html","序五"],["l","xu6.html","序六"],["l","xu7.html","序七"],["l","xu8.html","序八"],["l","xu9.html","序九"],["l","xu10.html","序十"],["l","tici.html","题词"],["l","liyan.html","例言"],["l","ticibuyi.html","题词补遗"],["l","p001.html","第一章 己酉正月"],["l","p002.html","第二章 二月"],["l","p003.html","第三章 闰二月"],["l","p004.html","第四章 三月"],["l","p005.html","第五章 四月"],["l","p006.html","第六章 五月"],["l","p007.html","第七章 六月"],["l","p008.html","第八章 七月"],["l","p009.html","第九章 八月"],["l","p010.html","第十章 九月"],["l","p011.html","第十一章 十月"],["l","p012.html","第十二章 十一月"],["l","p013.html","第十三章 十二月"],["l","p014.html","第十四章 庚戌正月至六月"],["l","ba.html","跋"],["l","ba2.html","跋二"],["l","ba3.html","跋三"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
