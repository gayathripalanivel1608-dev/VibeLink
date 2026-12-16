from fastapi import status

# REGISTER STATUS CODES
REGISTER_SUCCESS = status.HTTP_201_CREATED
REGISTER_BAD_REQUEST = status.HTTP_400_BAD_REQUEST
REGISTER_EMAIL_SEND_FAILED = status.HTTP_500_INTERNAL_SERVER_ERROR

# LOGIN STATUS CODES
LOGIN_SUCCESS = status.HTTP_200_OK
LOGIN_UNAUTHORIZED = status.HTTP_401_UNAUTHORIZED
LOGIN_FORBIDDEN = status.HTTP_403_FORBIDDEN


# OTP STATUS CODES
OTP_VERIFY_SUCCESS = status.HTTP_200_OK
OTP_RESEND_SUCCESS = status.HTTP_200_OK

OTP_USER_NOT_FOUND = status.HTTP_404_NOT_FOUND
OTP_BAD_REQUEST = status.HTTP_400_BAD_REQUEST
OTP_RESEND_TOO_MANY_REQUESTS = status.HTTP_429_TOO_MANY_REQUESTS
OTP_EMAIL_SEND_FAILED = status.HTTP_500_INTERNAL_SERVER_ERROR

#forgot password OTP status code
FORGOT_PASSWORD_SUCCESS = status.HTTP_200_OK
FORGOT_PASSWORD_BAD_REQUEST = status.HTTP_400_BAD_REQUEST
FORGOT_PASSWORD_TOO_MANY_REQUESTS = status.HTTP_429_TOO_MANY_REQUESTS

#reset password OTP status code
RESET_PASSWORD_SUCCESS = 200
RESET_PASSWORD_BAD_REQUEST = 400


# REGISTER MESSAGES
MSG_REGISTER_SUCCESS = "Registration successful. OTP sent to email."

MSG_EMAIL_ALREADY_REGISTERED = "Email already registered"

MSG_REGISTER_EMAIL_FAILED = "User created, but failed to send OTP email"

MSG_PASSWORD_MISMATCH = "Password and confirm_password do not match"


# LOGIN MESSAGES
MSG_LOGIN_SUCCESS = "Login successful"

MSG_INVALID_CREDENTIALS = "Invalid email or password"

MSG_ACCOUNT_DISABLED = "Account is disabled"

MSG_EMAIL_NOT_VERIFIED = "Please verify your email OTP first"


# OTP MESSAGES
MSG_OTP_USER_NOT_FOUND = "User not found"

MSG_OTP_ALREADY_VERIFIED = "Email is already verified"

MSG_OTP_NOT_FOUND = "No OTP record found"

MSG_OTP_NO_ACTIVE = "No active OTP found"

MSG_OTP_EXPIRED = "OTP has expired"

MSG_OTP_INVALID = "Invalid OTP"

MSG_OTP_MAX_ATTEMPTS = "Maximum OTP attempts exceeded"

MSG_OTP_RESEND_COOLDOWN = "Please wait before requesting another OTP"

MSG_OTP_VERIFIED = "Email verified successfully"

MSG_OTP_RESEND_SUCCESS = "New OTP sent successfully"

MSG_OTP_EMAIL_SEND_FAILED = "Failed to send OTP email"



#tokens
MSG_TOKEN_REFRESHTOKEN_EXPIRED  = "Invalid or expired refresh token"

MSG_USER_ACCOUNT_MISSING  = "User account is unavailable"

MSG_REFRESHTOKEN_SUCCESS  = "Tokens refreshed successfully"

# Refresh Token Messages

MSG_TOKEN_REFRESHTOKEN_EXPIRED =  "Invalid or expired refresh token"


USER_ACCOUNT_MISSING =  "User account is unavailable"


MSG_REFRESHTOKEN_SUCCESS = "Token refreshed successfully"


# Logout Message

MSG_LOGOUT_SUCCESS = "Logout successful"


#LOGOUT
MSG_LOGOUT_SUCCESS = "Logout successful"


# FORGOT PASSWORD

MSG_FORGOT_PASSWORD_SUCCESS =  "If the account exists, a password reset OTP will be sent."

MSG_FORGOT_PASSWORD_COOLDOWN = "Please wait 60 seconds before requesting another OTP."


# RESET PASSWORD
MSG_RESET_PASSWORD_SUCCESS =  "Password reset successfully. Please login with your new password."

MSG_RESET_OTP_INVALID ="Invalid or expired password reset OTP."

MSG_RESET_OTP_MAX_ATTEMPTS = "Maximum OTP attempts reached. Request a new OTP."
