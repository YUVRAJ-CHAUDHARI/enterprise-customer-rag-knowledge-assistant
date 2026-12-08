import { chromium } from "playwright";

const browser=await chromium.launch({headless:true});
try{
  const page=await browser.newPage({viewport:{width:1440,height:1000}});
  await page.goto("http://localhost:5173",{waitUntil:"networkidle"});
  await page.getByRole("button",{name:"Continue with single sign-on"}).click();
  await page.getByLabel(/username or email/i).fill("agent@northstar.demo");
  await page.getByLabel("Password").fill("northstar-demo");
  await page.getByRole("button",{name:/sign in/i}).click();
  await page.getByRole("heading",{name:"Overview"}).waitFor({timeout:30000});
  await page.getByText("agent@northstar.demo",{exact:true}).waitFor({timeout:10000});

  const storage=await page.evaluate(()=>({
    sessionKeys:Object.keys(sessionStorage),
    localKeys:Object.keys(localStorage)
  }));
  if(!storage.sessionKeys.some(key=>key.startsWith("oidc.user:"))){
    throw new Error("OIDC user state should be stored in sessionStorage.");
  }
  if(storage.localKeys.some(key=>key.startsWith("oidc.user:"))){
    throw new Error("OIDC user state must not be persisted in localStorage.");
  }

  await page.getByRole("button",{name:"Sign out"}).click();
  await page.getByRole("heading",{name:"Welcome back"}).waitFor({timeout:30000});
  const remaining=await page.evaluate(()=>Object.keys(sessionStorage).filter(key=>key.startsWith("oidc.user:")));
  if(remaining.length)throw new Error("OIDC user state should be cleared after sign-out.");
  console.log("Browser OIDC PKCE smoke passed: redirect login, server-resolved profile, session storage boundary and logout.");
}finally{
  await browser.close();
}
