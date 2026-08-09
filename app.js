document.addEventListener('DOMContentLoaded', () => {
  const root=document.documentElement, toggle=document.querySelector('#themeToggle');
  if(localStorage.theme) root.dataset.theme=localStorage.theme;
  toggle?.addEventListener('click',()=>{root.dataset.theme=root.dataset.theme==='light'?'dark':'light';localStorage.theme=root.dataset.theme});
  document.querySelectorAll('.toast').forEach(t=>setTimeout(()=>t.remove(),4500));
  const input=document.querySelector('#imageInput'), preview=document.querySelector('#imagePreview');
  input?.addEventListener('change',()=>{const f=input.files[0];if(f){preview.src=URL.createObjectURL(f);preview.style.display='block'}});
  const meal=document.querySelector('#meal'), prediction=document.querySelector('#prediction'), date=document.querySelector('[name=operation_date]');
  async function getPrediction(){if(!meal||!prediction||!date?.value)return; const r=await fetch(`/api/predict?meal=${meal.value}&date=${date.value}`);const d=await r.json();prediction.value=d.prediction}
  meal?.addEventListener('change',getPrediction); date?.addEventListener('change',getPrediction); getPrediction();
});
