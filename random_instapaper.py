#!/usr/bin/env python3

import json
import os
import random
import sys
import urllib.request
import urllib.parse
import base64
import hmac
import hashlib
import time
import ssl
from datetime import datetime, timedelta


def load_dotenv():
    """Load environment variables from .env file"""
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    if os.path.exists(env_path):
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    if line.startswith("export "):
                        line = line[7:]
                    key, value = line.split("=", 1)
                    os.environ[key.strip()] = value.strip().strip("\"'")


load_dotenv()

# Configuration
CACHE_FILE = os.path.expanduser("~/.alfred_random_instapaper_cache.json")
CACHE_DURATION = 300  # 5 minutes
LOG_FILE = os.path.expanduser("~/.alfred_random_instapaper.log")


class InstapaperManager:
    def __init__(self):
        self.consumer_key = os.getenv("INSTAPAPER_CONSUMER_ID")
        self.consumer_secret = os.getenv("INSTAPAPER_CONSUMER_SECRET")
        self.username = os.getenv("INSTAPAPER_USERNAME")
        self.password = os.getenv("INSTAPAPER_PASSWORD")

        if not all(
            [self.consumer_key, self.consumer_secret, self.username, self.password]
        ):
            self.log_error("Missing required environment variables")
            raise ValueError("Missing required Instapaper credentials")

    def get_oauth_token(self):
        """Get OAuth token using xAuth"""

        try:
            url = "https://www.instapaper.com/api/1/oauth/access_token"

            timestamp = str(int(time.time()))
            nonce = timestamp  # Use timestamp as nonce for simplicity

            # OAuth parameters
            oauth_params = {
                "oauth_consumer_key": self.consumer_key,
                "oauth_nonce": nonce,
                "oauth_signature_method": "HMAC-SHA1",
                "oauth_timestamp": timestamp,
                "oauth_version": "1.0",
                "x_auth_mode": "client_auth",
                "x_auth_password": self.password,
                "x_auth_username": self.username,
            }

            # Create signature
            signature_base = self.create_signature_base("POST", url, oauth_params)
            signing_key = f"{self.consumer_secret}&"
            signature = base64.b64encode(
                hmac.new(
                    signing_key.encode(), signature_base.encode(), hashlib.sha1
                ).digest()
            ).decode()

            oauth_params["oauth_signature"] = signature

            # Create authorization header (only OAuth params)
            oauth_only_params = {
                k: v for k, v in oauth_params.items() if k.startswith("oauth_")
            }
            auth_header = "OAuth " + ", ".join(
                f'{k}="{v}"' for k, v in oauth_only_params.items()
            )

            # Prepare request
            req = urllib.request.Request(url, method="POST")
            req.add_header("Authorization", auth_header)
            req.add_header("Content-Type", "application/x-www-form-urlencoded")

            # Request body
            data = urllib.parse.urlencode(
                {
                    "x_auth_mode": "client_auth",
                    "x_auth_username": self.username,
                    "x_auth_password": self.password,
                }
            ).encode()

            # SSL context for macOS certificate issues
            context = ssl.create_default_context()
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE

            with urllib.request.urlopen(
                req, data=data, timeout=10, context=context
            ) as response:
                response_data = response.read().decode()
                params = urllib.parse.parse_qs(response_data)

                token = params.get("oauth_token", [None])[0]
                token_secret = params.get("oauth_token_secret", [None])[0]

                return token, token_secret

        except Exception as e:
            self.log_error(f"OAuth error: {str(e)}")
            return None, None

    def create_signature_base(self, method, url, params):
        """Create OAuth signature base string"""
        sorted_params = sorted(params.items())
        param_string = "&".join(
            [
                f"{urllib.parse.quote(str(k), safe='')}={urllib.parse.quote(str(v), safe='')}"
                for k, v in sorted_params
            ]
        )
        return f"{method}&{urllib.parse.quote(url, safe='')}&{urllib.parse.quote(param_string, safe='')}"

    def get_instapaper_articles(self):
        """Fetch unread articles from Instapaper"""
        token, token_secret = self.get_oauth_token()
        if not token or not token_secret:
            return []

        try:
            url = "https://www.instapaper.com/api/1/bookmarks/list"

            timestamp = str(int(time.time()))
            nonce = timestamp

            # OAuth parameters
            oauth_params = {
                "oauth_consumer_key": self.consumer_key,
                "oauth_nonce": nonce,
                "oauth_signature_method": "HMAC-SHA1",
                "oauth_timestamp": timestamp,
                "oauth_token": token,
                "oauth_version": "1.0",
                "limit": "50",
            }

            # Create signature
            signature_base = self.create_signature_base("POST", url, oauth_params)
            signing_key = f"{self.consumer_secret}&{token_secret}"
            signature = base64.b64encode(
                hmac.new(
                    signing_key.encode(), signature_base.encode(), hashlib.sha1
                ).digest()
            ).decode()

            oauth_params["oauth_signature"] = signature

            # Create authorization header (only OAuth params)
            oauth_only_params = {
                k: v for k, v in oauth_params.items() if k.startswith("oauth_")
            }
            auth_header = "OAuth " + ", ".join(
                f'{k}="{v}"' for k, v in oauth_only_params.items()
            )

            # Prepare request
            req = urllib.request.Request(url, method="POST")
            req.add_header("Authorization", auth_header)
            req.add_header("Content-Type", "application/x-www-form-urlencoded")

            # Request body
            data = urllib.parse.urlencode({"limit": "50"}).encode()

            # SSL context for macOS certificate issues
            context = ssl.create_default_context()
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE

            with urllib.request.urlopen(
                req, data=data, timeout=10, context=context
            ) as response:
                response_data = json.loads(response.read().decode())

            # Parse articles from response
            articles = []
            if isinstance(response_data, list):
                for item in response_data:
                    if isinstance(item, dict) and item.get("type") == "bookmark":
                        title = item.get("title", "").strip()
                        url = item.get("url", "").strip()

                        if url and title:
                            articles.append(
                                {"title": title, "url": url, "source": "Instapaper"}
                            )

            return articles

        except Exception as e:
            self.log_error(f"Instapaper API error: {str(e)}")
            return []

    def load_cache(self):
        """Load cached articles if still valid"""
        try:
            if os.path.exists(CACHE_FILE):
                with open(CACHE_FILE, "r") as f:
                    cache_data = json.load(f)

                cache_time = datetime.fromisoformat(cache_data.get("timestamp", ""))
                if datetime.now() - cache_time < timedelta(seconds=CACHE_DURATION):
                    return cache_data.get("articles", [])
        except Exception:
            pass
        return None

    def save_cache(self, articles):
        """Save articles to cache"""
        try:
            cache_data = {"timestamp": datetime.now().isoformat(), "articles": articles}
            with open(CACHE_FILE, "w") as f:
                json.dump(cache_data, f)
        except Exception as e:
            self.log_error(f"Cache save error: {str(e)}")

    def get_all_articles(self, force_refresh=False):
        """Get all articles from Instapaper"""
        if not force_refresh:
            cached_articles = self.load_cache()
            if cached_articles:
                return cached_articles

        articles = self.get_instapaper_articles()

        if articles:
            self.save_cache(articles)

        return articles

    def log_error(self, message):
        """Log error messages to file"""
        try:
            with open(LOG_FILE, "a") as f:
                timestamp = datetime.now().isoformat()
                f.write(f"{timestamp}: {message}\n")
        except Exception:
            # Silently fail if we can't write to log
            pass


def main():
    """Select and output one random Instapaper article URL"""
    try:
        instapaper_manager = InstapaperManager()
        articles = instapaper_manager.get_all_articles()

        if articles:
            random_article = random.choice(articles)
            print(random_article["url"])
        else:
            print("No articles found")

    except ValueError as e:
        print(f"Configuration error: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
