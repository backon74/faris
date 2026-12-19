export const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || "/api/v1";

/** True while the app answers from its own mock routes in app/api/v1. */
export const IS_MOCK = API_BASE_URL === "/api/v1";

export const LANGUAGE_COOKIE = "faris_language";

export const STUDENT_GATEWAY_URL = "https://aubh.edu.bh/student-gateway/";
export const AUBH_PHONE = "+973 7799 9997";
