# Facebook Group Scraper with Playwright

A Python-based Facebook group scraper that extracts posts, author information, and phone numbers from Facebook groups using Playwright browser automation.

## Features

- 🔐 **Authenticated Scraping**: Uses Facebook session authentication to access private groups
- 📝 **Post Extraction**: Extracts author, timestamp, post text, and URLs from group posts
- 📱 **Phone Number Detection**: Automatically extracts phone numbers from post content including:
  - 10-digit Indian format numbers
  - US/International formatted numbers
  - WhatsApp/International numbers with `+` prefix
  - Contact label patterns like "Contact No.", "Contact Number", etc.
- 🔄 **See More Expansion**: Automatically clicks "See more" buttons to reveal hidden post content
- 📊 **JSON Output**: Returns structured JSON with all extracted data
- ⚙️ **Configurable**: Supports custom scrolling, post limits, and group URLs

## Prerequisites

- Python 3.8+
- Playwright
- A Facebook account with access to the target group

## Installation

1. **Clone the repository**:
```bash
git clone https://github.com/matthewdonsemail-lab/facebook_playwright.git
cd facebook_playwright
```

2. **Create and activate virtual environment**:
```bash
python -m venv venv
.\venv\Scripts\Activate.ps1  # On Windows
source venv/bin/activate      # On macOS/Linux
```

3. **Install dependencies**:
```bash
pip install -r requirements.txt
```

4. **Install Playwright browsers**:
```bash
python -m playwright install
```

## Setup: Getting Facebook Authentication

Before running the scraper, you need to authenticate with Facebook.

### Step 1: Create Authentication Session
```bash
python save_fb_auth.py
```

This will:
- Open Firefox browser to Facebook login
- Wait for you to manually log in
- Save your session to `.profiles/facebook/auth.json`

**Important**: Keep the `.profiles/facebook/auth.json` file safe - it contains your session credentials.

### Step 2: Run the Scraper

```bash
python scrape_group.py [OPTIONS]
```

## Usage

### Basic Usage (Default Group)
```bash
python scrape_group.py
```
Scrapes the default group (configured in the script) with default settings.

### Custom Group URL
```bash
python scrape_group.py --url "https://www.facebook.com/groups/YOUR_GROUP_ID"
```

### Limit Number of Posts
```bash
python scrape_group.py --max-posts 20
```

### Custom Scroll Settings
```bash
python scrape_group.py --scrolls 10 --scroll-delay 2.5
```

### Headless Mode (No Browser Window)
```bash
python scrape_group.py --headless
```

### Complete Example
```bash
python scrape_group.py --url "https://www.facebook.com/groups/YOUR_GROUP_ID" --max-posts 50 --scrolls 5 --scroll-delay 2 --headless
```

## Command Line Options

| Option | Default | Description |
|--------|---------|-------------|
| `--url` | Default group ID | Facebook group URL to scrape |
| `--max-posts` | 0 (all) | Maximum number of posts to extract |
| `--scrolls` | 5 | Number of scroll actions to perform |
| `--scroll-delay` | 2.0 | Delay between scrolls in seconds |
| `--headless` | False | Run browser in headless mode (no window) |

## Output Format

The scraper outputs a JSON file with the following structure:

```json
{
  "count": 5,
  "posts": [
    {
      "author": "John Doe",
      "author_url": "https://www.facebook.com/profile.php?id=123456",
      "timestamp": "2 hours ago",
      "post_id": "unique_post_id",
      "post_url": "https://www.facebook.com/groups/xxx/permalink/yyy/",
      "text": "Post content here",
      "raw_text": "Raw content with extra metadata",
      "clean_text": "Processed clean text",
      "phone_numbers": [
        "9876543210",
        "+1-555-0123"
      ]
    }
  ]
}
```

### Field Descriptions

- **author**: Name of the post author
- **author_url**: Link to author's profile
- **timestamp**: When the post was created or shared
- **post_id**: Unique identifier for the post
- **post_url**: Direct link to the post
- **text**: Main post content
- **raw_text**: Text content with metadata
- **clean_text**: Cleaned and processed text
- **phone_numbers**: Array of detected phone numbers in the post

## Phone Number Detection

The scraper uses multiple regex patterns to detect phone numbers:

1. **10-digit format**: `1234567890`
2. **US/International**: `(555) 123-4567` or `555.123.4567`
3. **WhatsApp/International**: `+18005551234`
4. **Contact labels**: Detects "Contact No.", "Contact Number", "Contact Us", etc.

Both visible and hidden (behind "See more" buttons) numbers are extracted.

## Features in Detail

### "See More" Button Handling
The scraper automatically detects and clicks "See more" buttons to reveal truncated post content. This ensures that phone numbers hidden in long posts are extracted.

The process:
1. Clicks visible "See more" elements
2. Waits for DOM updates (3000ms)
3. Re-extracts posts to capture newly revealed content
4. Runs up to 3 attempts to catch all "See more" buttons

### Deduplication
The scraper automatically removes duplicate posts based on:
- Post URL (preferred)
- Author name combined with post text (fallback)

## Troubleshooting

### "Target page closed" Error
This usually means the session authentication failed or the browser was closed. Make sure:
1. You've run `save_fb_auth.py` to create the authentication session
2. The `.profiles/facebook/auth.json` file exists and is valid
3. Your authentication session hasn't expired

### No Posts Found
- Check that the group URL is correct and accessible
- Ensure you're a member of the group
- Try increasing the `--scrolls` parameter

### Phone Numbers Not Detected
- The post might not contain phone numbers
- Some formats might need additional regex patterns
- Check the raw_text field to verify the number format

### Authentication Session Expired
Run `save_fb_auth.py` again to create a fresh authentication session.

## Project Structure

```
facebook_playwright/
├── scrape_group.py           # Main scraper script
├── fb_extract.py             # Post extraction utilities
├── save_fb_auth.py           # Authentication setup script
├── requirements.txt          # Python dependencies
├── README.md                 # This file
└── .profiles/
    └── facebook/
        └── auth.json         # Saved Facebook session (auto-created)
```

## Performance Tips

1. **Use headless mode** for faster execution: `--headless`
2. **Reduce scroll delay** if posts load quickly: `--scroll-delay 1`
3. **Set max-posts limit** to avoid long runs: `--max-posts 50`
4. **Run during off-peak hours** for faster page loads

## Important Notes

⚠️ **Legal & Ethical Considerations**:
- Respect Facebook's Terms of Service
- Only scrape groups you have access to
- Use extracted data responsibly
- Don't scrape personal information for unauthorized purposes
- Contact information should only be used with proper consent

## Requirements

See `requirements.txt` for full list of dependencies:
- playwright
- Additional dependencies as needed

## Contributing

Pull requests are welcome! For major changes, please open an issue first to discuss what you would like to change.

## License

MIT License - See LICENSE file for details

## Support

For issues, questions, or feature requests, please open an issue on GitHub or contact the maintainers.

---

**Last Updated**: March 1, 2026  
**Version**: 1.0.0
