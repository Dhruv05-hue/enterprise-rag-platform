
import api from "./api";

// Backend response types
export interface User {
  id: number;
  email: string;
  is_active: boolean;
  email_verified: boolean;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface MessageResponse {
  message: string;
}

// Registration
export interface RegisterRequest {
  email: string;
  password: string;
}

// OTP verification
export interface OTPVerificationRequest {
  email: string;
  otp: string;
}

// Password reset
export interface PasswordResetRequest {
  email: string;
  otp: string;
  new_password: string;
}

// Register a new user
export const register = async (data: RegisterRequest) => {
  const response = await api.post<User>("/auth/register", data);
  return response.data;
};

// Verify email using OTP
export const verifyEmail = async (data: OTPVerificationRequest) => {
  const response = await api.post<MessageResponse>(
    "/auth/verify-email",
    data
  );
  return response.data;
};

// Resend verification OTP
export const resendVerification = async (email: string) => {
  const response = await api.post<MessageResponse>(
    "/auth/resend-verification",
    { email }
  );
  return response.data;
};

// Login using OAuth2 form data
export const login = async (email: string, password: string) => {
  const formData = new URLSearchParams();

  formData.append("username", email);
  formData.append("password", password);

  const response = await api.post<TokenResponse>(
    "/auth/login",
    formData,
    {
      headers: {
        "Content-Type": "application/x-www-form-urlencoded",
      },
    }
  );

  return response.data;
};

// Retrieve authenticated user
export const getCurrentUser = async () => {
  const response = await api.get<User>("/auth/me");
  return response.data;
};

// Logout
export const logout = async () => {
  const response = await api.post<MessageResponse>("/auth/logout");
  return response.data;
};

// Request password reset OTP
export const forgotPassword = async (email: string) => {
  const response = await api.post<MessageResponse>(
    "/auth/forgot-password",
    { email }
  );
  return response.data;
};

// Reset password using OTP
export const resetPassword = async (data: PasswordResetRequest) => {
  const response = await api.post<MessageResponse>(
    "/auth/reset-password",
    data
  );
  return response.data;
};
