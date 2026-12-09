const form=document.querySelector('#action-form'), heading=document.querySelector('#action-heading'), copy=document.querySelector('#action-copy'), result=document.querySelector('#action-result');
const params=new URLSearchParams(location.hash.slice(1));
const action=params.get('action'), token=params.get('token');
history.replaceState(null,'',location.pathname);
function input(label,name,type='password',autocomplete='new-password'){return `<div class="field"><label for="act-${name}">${label}</label><input id="act-${name}" name="${name}" type="${type}" autocomplete="${autocomplete}" required minlength="12" maxlength="256"></div>`}
if(!token||!['verify_email','reset_password'].includes(action)){
  heading.textContent='This link is not valid';copy.textContent='It may have expired or already been used. Request a fresh link from the sign-in screen.';
}else{
  form.hidden=false;
  if(action==='verify_email'){
    heading.textContent='Verify your email';copy.textContent='Confirm this one-time request to activate email verification for your account.';
    form.innerHTML='<button class="button primary" type="submit">Verify email</button>';
  }else{
    heading.textContent='Choose a new password';copy.textContent='Use at least 12 characters. Your existing sessions will be signed out.';
    form.innerHTML=input('New password','password')+input('Confirm new password','confirm')+'<button class="button primary" type="submit">Reset password</button>';
  }
  form.onsubmit=async event=>{
    event.preventDefault();result.textContent='';
    const body={token};
    if(action==='reset_password'){
      const password=new FormData(form).get('password'), confirm=new FormData(form).get('confirm');
      if(password!==confirm){result.textContent='Those passwords do not match.';return}
      body.password=password;
    }
    try{
      const response=await fetch('/api/auth/'+(action==='verify_email'?'verification/confirm':'password-reset/confirm'),{method:'POST',headers:{'Content-Type':'application/json'},credentials:'same-origin',body:JSON.stringify(body)});
      const data=await response.json();if(!response.ok)throw new Error(data.detail||'This link could not be used.');
      form.hidden=true;result.textContent=data.message;
      if(action==='reset_password')setTimeout(()=>location.replace('/'),1300);
      else setTimeout(()=>location.replace('/'),1300);
    }catch(error){result.textContent=error.message}
  };
}