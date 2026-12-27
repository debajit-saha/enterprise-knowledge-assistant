
import { useMsal } from "@azure/msal-react";
import { loginRequest } from "../authConfig";

export default function Login() {
  const { instance, accounts } = useMsal();

  const account = accounts[0];

  const handleLogin = () => {
    void instance.loginRedirect(loginRequest);
  };

  const handleLogout = () => {
    void instance.logoutRedirect();
  };

  return (
    <div className="auth-actions">
      {account ? (
        <>
          <span className="auth-user">
            {account.name || account.username}
          </span>

          <button
            className="auth-button auth-button-secondary"
            onClick={handleLogout}
          >
            Logout
          </button>
        </>
      ) : (
        <button
          className="auth-button auth-button-primary"
          onClick={handleLogin}
        >
          Sign in with Microsoft
        </button>
      )}
    </div>
  );
}
