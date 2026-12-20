// ============================================================
//  إعدادات الموقع — الملف الوحيد اللي بتعدّله عند النشر
// ============================================================
window.APP_CONFIG = {
    // عنوان الـ backend (FastAPI). أثناء التطوير:
    API_BASE_URL: ["localhost", "127.0.0.1"].includes(location.hostname) ? "http://127.0.0.1:8000" : "",
  
    // Kept for compatibility with existing site settings.
    DRAFT_MODE: true,
    PRICE_ON_REQUEST_TEXT: "السعر عند الطلب"
  };
