// Filtry i „Pokaż więcej”. Bez skryptu strona pokazuje całą listę.
{
const ile={media:10,wideo:5,klub:8};let t='all';const lim={...ile};
const rysuj=()=>{for(const k of document.querySelectorAll('.k')){const id=k.id;let n=0,z=0;for(const li of k.querySelectorAll('li')){const ok=t==='all'||(li.dataset.t||'').split(' ').includes(t);if(ok)n++;li.hidden=!ok||n>lim[id];if(ok&&n>lim[id])z++}k.querySelector('h2 span').textContent=n;const b=k.querySelector('.wiecej');b.hidden=!z;b.textContent=`Pokaż więcej (${z})`}};
document.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;
 if(b.dataset.f){t=b.dataset.f;Object.assign(lim,ile);b.parentElement.querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed',x===b));rysuj()}
 else if(b.classList.contains('wiecej')){lim[b.closest('.k').id]+=10;rysuj()}
 else if(b.dataset.s!==undefined){b.parentElement.querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed',x===b));document.querySelectorAll('.pl').forEach(p=>p.hidden=!(b.dataset.s==='all'||p.dataset.w===b.dataset.s))}});
if(document.querySelector('.k'))rysuj();
document.querySelectorAll('.f').forEach(f=>f.hidden=false);
}
