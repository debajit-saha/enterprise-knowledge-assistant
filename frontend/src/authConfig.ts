
import { LogLevel } from "@azure/msal-browser";
import type { Configuration } from "@azure/msal-browser";

const CLIENT_ID = "4d9f0c32-a3a9-49f3-8cbd-d4d93273a893";
const TENANT_ID = "3575b9db-2c31-48bb-99d3-ea2bbe6f6afa";
const API_CLIENT_ID = "c9531f29-9d14-491b-936b-5f41ea4df6a5";

export const msalConfig: Configuration = {
  auth: {
    clientId: CLIENT_ID,
    authority: `https://login.microsoftonline.com/${TENANT_ID}`,
    redirectUri: "http://localhost:5173",
    postLogoutRedirectUri: "http://localhost:5173",
  },

  cache: {
    cacheLocation: "sessionStorage",
  },

  system: {
    loggerOptions: {
      logLevel: LogLevel.Warning,
      piiLoggingEnabled: false,
    },
  },
};

export const loginRequest = {
  scopes: ["openid", "profile", "email"],
};

export const apiRequest = {
  scopes: [`api://${API_CLIENT_ID}/access_as_user`],
};
