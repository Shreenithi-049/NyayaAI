export const getToken = () => localStorage.getItem("token");

export const isAuthenticated = () => !!getToken();

export const getErrorMessage = (error) =>
  error?.response?.data?.message ||
  error?.response?.data?.detail ||
  error?.message ||
  "Something went wrong. Please try again.";

const AUTH_ERROR_KEYS = {
  "Invalid credentials": "errors.invalidCredentials",
  "An account with this email already exists. Please sign in.": "errors.accountExists",
  "Full name is required": "errors.fullNameRequired",
  "Police registration is not available.": "errors.policeRegistrationUnavailable",
  "Incorrect verification code. Please try again.": "errors.verificationCodeIncorrect",
  "No pending email verification found.": "errors.noPendingEmail",
  "This verification code has expired. Please request a new code.": "errors.verificationCodeExpired",
  "Too many incorrect attempts. Please request a new code.": "errors.verificationAttemptsExceeded",
  "Email verification is not configured. Add the backend SMTP settings and try again.": "errors.emailVerificationUnavailable",
  "We couldn't send the verification email right now. Please try again.": "errors.verificationEmailFailed",
};

export const getLocalizedAuthError = (error, t) => {
  const message = error?.response?.data?.detail || error?.response?.data?.message;
  const resendCooldown = typeof message === "string" && message.match(/^Resend available in (\d+) seconds\.?$/i);

  if (resendCooldown) return t("auth.resendAvailableIn", { count: Number(resendCooldown[1]) });
  if (message && AUTH_ERROR_KEYS[message]) return t(AUTH_ERROR_KEYS[message]);
  return t("errors.authRequestFailed");
};

export const updateLocalizedValidity = (event, t) => {
  const input = event.currentTarget;
  if (event.type === "input") {
    input.setCustomValidity("");
    return;
  }

  input.setCustomValidity(
    input.validity.valueMissing
      ? t("auth.fieldRequired")
      : input.validity.typeMismatch
      ? t("auth.invalidEmail")
      : ""
  );
};

export const formatDate = (dateStr) => {
  if (!dateStr) return "";
  return new Date(dateStr).toLocaleDateString("en-IN", {
    year: "numeric",
    month: "long",
    day: "numeric",
  });
};
