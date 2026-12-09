import {UserManager, WebStorageStateStore} from "oidc-client-ts";

const authority=import.meta.env.VITE_OIDC_AUTHORITY||"";
const clientId=import.meta.env.VITE_OIDC_CLIENT_ID||"";

export const oidcManager=authority&&clientId?new UserManager({
  authority,
  client_id:clientId,
  redirect_uri:import.meta.env.VITE_OIDC_REDIRECT_URI||`${window.location.origin}/auth/callback`,
  post_logout_redirect_uri:import.meta.env.VITE_OIDC_POST_LOGOUT_REDIRECT_URI||window.location.origin,
  response_type:"code",
  scope:"openid profile email",
  // V1 uses interactive re-authentication at expiry; background silent refresh is disabled.\n  automaticSilentRenew:false,
  monitorSession:false,
  loadUserInfo:false,
  userStore:new WebStorageStateStore({store:window.sessionStorage}),
  stateStore:new WebStorageStateStore({store:window.sessionStorage})
}):null;
