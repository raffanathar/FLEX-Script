import os
import time
import pickle
import smtplib
import winsound
import logging
from email.mime.text import MIMEText
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from dotenv import load_dotenv
from plyer import notification

# Load environment variables
load_dotenv()
USERNAME = os.getenv("USERNAME")
PASSWORD = os.getenv("PASSWORD")
EMAIL_SENDER = os.getenv("EMAIL_SENDER")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD")
EMAIL_RECEIVER = os.getenv("EMAIL_RECEIVER")

# Configuration
COOKIE_FILE = "portal_cookies.pkl"
LOGIN_URL = "https://flexstudent.nu.edu.pk/Login"
DASHBOARD_URL = "https://flexstudent.nu.edu.pk/"
CHECK_INTERVAL = 60  # seconds
MAX_RETRIES = 3

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('portal_monitor.log'),
        logging.StreamHandler()
    ]
)

# Configure Selenium
options = Options()
options.add_argument("--no-sandbox")
options.add_argument("--disable-dev-shm-usage")
options.add_argument("start-maximized")
options.add_argument("--disable-blink-features=AutomationControlled")
options.add_experimental_option("excludeSwitches", ["enable-automation"])
options.add_experimental_option('useAutomationExtension', False)

driver = webdriver.Chrome(options=options)


def play_sound(alert_type="error"):
    """Play different sounds for different alerts"""
    try:
        if alert_type == "error":
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        elif alert_type == "warning":
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
        elif alert_type == "success":
            winsound.MessageBeep(winsound.MB_ICONQUESTION)
        else:
            winsound.Beep(1000, 500)
    except Exception as e:
        logging.warning(f"Couldn't play sound: {e}")


def send_email_alert():
    try:
        msg = MIMEText("🚀 Registration is OPEN! Login now to the portal.")
        msg["Subject"] = "URGENT: NU Registration Alert"
        msg["From"] = EMAIL_SENDER
        msg["To"] = EMAIL_RECEIVER

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(EMAIL_SENDER, EMAIL_PASSWORD)
            server.send_message(msg)

        logging.info("Email alert sent successfully")
        play_sound("success")
    except Exception as e:
        logging.error(f"Failed to send email: {e}")
        play_sound("error")


def send_desktop_alert():
    try:
        notification.notify(
            title="NU Registration Alert 🚀",
            message="Registration is OPEN! Hurry up!",
            timeout=10
        )
        logging.info("Desktop notification sent")
        play_sound("success")
    except Exception as e:
        logging.error(f"Failed to send desktop notification: {e}")
        play_sound("error")


def save_cookies():
    try:
        with open(COOKIE_FILE, "wb") as f:
            pickle.dump(driver.get_cookies(), f)
        logging.info("Cookies saved successfully")
    except Exception as e:
        logging.error(f"Failed to save cookies: {e}")
        play_sound("error")


def load_cookies():
    try:
        if os.path.exists(COOKIE_FILE):
            driver.get(DASHBOARD_URL)
            time.sleep(2)

            with open(COOKIE_FILE, "rb") as f:
                cookies = pickle.load(f)

            for cookie in cookies:
                if 'nu.edu.pk' in cookie['domain']:
                    driver.add_cookie(cookie)

            logging.info("Cookies loaded successfully")
            return True
        return False
    except Exception as e:
        logging.error(f"Failed to load cookies: {e}")
        play_sound("error")
        return False


def is_logged_in():
    try:
        driver.get(DASHBOARD_URL)
        time.sleep(3)  # Allow page to load

        # Save current state for debugging
        driver.save_screenshot("login_validation.png")
        with open("page_source.html", "w", encoding="utf-8") as f:
            f.write(driver.page_source)

        # Check multiple indicators of successful login
        login_indicators = [
            # Positive indicators (any of these suggest we're logged in)
            (By.XPATH, "//a[contains(., 'Logout') or contains(., 'Sign Out')]"),
            (By.XPATH,
             "//*[contains(text(), 'Dashboard') or contains(text(), 'Welcome')]"),
            (By.CSS_SELECTOR, "img.user-avatar, .user-profile"),

            # Negative indicators (any of these suggest we're NOT logged in)
            (By.ID, "loginForm"),  # Login form still present
            (By.XPATH, "//h1[contains(text(), 'Sign In')]")
        ]

        # Check positive indicators first
        for by, locator in login_indicators[:3]:
            try:
                if driver.find_elements(by, locator):
                    logging.info(f"Found login indicator: {locator}")
                    return True
            except:
                continue

        # Check negative indicators
        for by, locator in login_indicators[3:]:
            try:
                if driver.find_elements(by, locator):
                    logging.warning(f"Found logout indicator: {locator}")
                    play_sound("warning")
                    return False
            except:
                continue

        # If we get here, the status is unclear
        logging.warning(
            "Login status unclear - no definitive indicators found")
        play_sound("warning")
        return False

    except Exception as e:
        logging.error(f"Login verification error: {e}")
        play_sound("error")
        return False


def manual_login():
    try:
        logging.info("Manual login required")
        driver.get(LOGIN_URL)
        time.sleep(2)

        input("Please login manually and press Enter when done...")

        if is_logged_in():
            save_cookies()
            logging.info("Login successful, cookies saved")
            play_sound("success")
            return True
        else:
            logging.error("Login verification failed")
            play_sound("error")
            return False
    except Exception as e:
        logging.error(f"Manual login failed: {e}")
        play_sound("error")
        return False


def navigate_to_registration():
    for attempt in range(MAX_RETRIES):
        try:
            logging.info(f"Attempt {attempt+1} to navigate to registration")

            driver.get(DASHBOARD_URL)
            time.sleep(3)

            # Try to expand menu if collapsed
            try:
                menu_button = WebDriverWait(driver, 10).until(
                    EC.element_to_be_clickable((By.CSS_SELECTOR, ".navbar-toggle, .menu-toggle")))
                menu_button.click()
                logging.info("Expanded menu")
                time.sleep(1)
            except:
                logging.info("No menu toggle found")

            # Find registration link with multiple possible identifiers
            identifiers = [
                "//a[contains(., 'Course Registration')]",
                "//a[contains(., 'Registration')]",
                "//a[contains(@href, 'Registration')]",
                "//li/a[contains(., 'Register')]"
            ]

            for identifier in identifiers:
                try:
                    link = WebDriverWait(driver, 5).until(
                        EC.element_to_be_clickable((By.XPATH, identifier)))
                    link.click()
                    logging.info(
                        f"Clicked registration link using: {identifier}")
                    break
                except:
                    continue

            time.sleep(5)

            # Verify successful navigation
            if "registration" in driver.current_url.lower():
                logging.info("Reached registration page")
                return True

            logging.warning(f"Unexpected page: {driver.current_url}")
            driver.save_screenshot(f"nav_error_{attempt}.png")

        except Exception as e:
            logging.error(f"Navigation attempt {attempt+1} failed: {e}")
            play_sound("warning")

    logging.error("All navigation attempts failed")
    play_sound("error")
    return False


def check_registration_open():
    try:
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        driver.save_screenshot(f"reg_check_{timestamp}.png")
        logging.info("Saved registration page screenshot")

        # Enhanced detection logic
        registration_open = False

        # Check 1: Registration button state
        try:
            register_btn = WebDriverWait(driver, 3).until(
                EC.presence_of_element_located(
                    (By.XPATH, "//button[contains(., 'Register') or contains(., 'Proceed')]"))
            )
            if register_btn.is_enabled():
                logging.info("Active registration button found")
                registration_open = True
        except:
            pass

        # Check 2: Course table content
        try:
            course_rows = driver.find_elements(
                By.XPATH, "//table[@id='courseTable']/tbody/tr")
            if len(course_rows) > 0:
                logging.info(f"Found {len(course_rows)} course rows")
                registration_open = True

                # Additional check for available courses
                available_courses = driver.find_elements(
                    By.XPATH, "//tr[.//button[contains(., 'Add')]]")
                if len(available_courses) > 0:
                    logging.info(
                        f"Found {len(available_courses)} available courses")
                    registration_open = True
        except:
            pass

        # Check 3: Status message
        try:
            status_msg = driver.find_element(
                By.XPATH, "//div[contains(@class, 'status-message')]").text.lower()
            if "open" in status_msg and "closed" not in status_msg:
                logging.info(f"Status message indicates open: {status_msg}")
                registration_open = True
        except:
            pass

        # Check 4: Warning messages absence
        try:
            warnings = driver.find_elements(
                By.XPATH, "//div[contains(., 'not available') or contains(., 'closed')]")
            if warnings and any(w.is_displayed() for w in warnings):
                logging.info("Found closure warnings")
                registration_open = False
        except:
            pass

        if registration_open:
            logging.critical("REGISTRATION IS OPEN!")
            # Additional verification screenshot
            driver.save_screenshot(f"reg_open_{timestamp}.png")
            return True

        logging.info("Registration not yet open")
        return False

    except Exception as e:
        logging.error(f"Error checking registration status: {e}")
        play_sound("error")
        return False


def main():
    logging.info("Starting NU Registration Monitor")

    try:
        # Initial authentication
        if not (load_cookies() and is_logged_in()) and not manual_login():
            logging.error("Failed to establish initial login")
            return

        check_count = 0
        while True:
            check_count += 1
            logging.info(f"\n=== Check #{check_count} ===")

            try:
                if navigate_to_registration():
                    if check_registration_open():
                        logging.critical("REGISTRATION IS OPEN!")
                        send_desktop_alert()
                        send_email_alert()
                        break
                    else:
                        logging.info("Registration not yet open")
                else:
                    logging.warning("Navigation failed, re-authenticating")
                    if not manual_login():
                        logging.error("Re-authentication failed")

                logging.info(f"Waiting {CHECK_INTERVAL} seconds...")
                time.sleep(CHECK_INTERVAL)

            except Exception as e:
                logging.error(f"Check failed: {e}")
                play_sound("error")
                time.sleep(300)  # Wait 5 minutes after errors

    except KeyboardInterrupt:
        logging.info("Script stopped by user")
    finally:
        driver.quit()
        logging.info("Browser closed")


if __name__ == "__main__":
    main()
