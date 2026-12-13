import React, { createContext, useCallback, useContext, useState } from "react";
import { loginUser, registerUser } from "../services/api";

const USER_STORAGE_KEY = "scp_user";

const AuthContext = createContext({
  user: null,
  isAuthenticated: false,
  authLoading: false,
  login: async () => {},
  register: async () => {},
  logout: () => {},
});

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const raw = window.localStorage.getItem(USER_STORAGE_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  });
  const [authLoading, setAuthLoading] = useState(false);

  const persistUser = useCallback((nextUser) => {
    setUser(nextUser);
    try {
      if (nextUser) {
        window.localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(nextUser));
      } else {
        window.localStorage.removeItem(USER_STORAGE_KEY);
      }
    } catch {
      // Ignore storage errors.
    }
  }, []);

  /**
   * Authenticates via POST /api/v1/auth/login.
   * The backend stores the JWT inside an HttpOnly cookie ('access_token')
   * and returns the non-sensitive UserResponse payload.
   */
  const login = useCallback(
    async ({ email, password }) => {
      setAuthLoading(true);
      try {
        const userData = await loginUser({ email, password });
        persistUser(userData);
        return userData;
      } finally {
        setAuthLoading(false);
      }
    },
    [persistUser]
  );

  /**
   * Registers a new farmer account via POST /api/v1/auth/register.
   * Does not automatically log in; returns created UserResponse.
   */
  const register = useCallback(async ({ full_name, email, password }) => {
    setAuthLoading(true);
    try {
      const createdUser = await registerUser({ full_name, email, password });
      return createdUser;
    } finally {
      setAuthLoading(false);
    }
  }, []);

  /**
   * Clears local session display state.
   * Note: Backend does not expose a logout endpoint; HttpOnly cookie expires per server policy.
   */
  const logout = useCallback(() => {
    persistUser(null);
  }, [persistUser]);

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: Boolean(user),
        authLoading,
        login,
        register,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
