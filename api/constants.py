"""Constants for Facebook API automation."""

# Selectors
MESSAGE_BUTTON_SELECTOR = '[role="button"]'
MESSAGE_DIALOG_SELECTOR = '[role="dialog"][aria-label*="Message"]'
TEXTAREA_SELECTOR = 'textarea'
SEND_BUTTON_ARIA_LABEL = 'Send Message'

# Timeouts (milliseconds)
DIALOG_OPEN_TIMEOUT = 5000
MESSAGE_SEND_TIMEOUT = 10000
PAGE_LOAD_TIMEOUT = 30000

# URLs
FACEBOOK_BASE_URL = 'https://www.facebook.com'
GRAPHQL_ENDPOINT = '/api/graphql/'

# GraphQL
GRAPHQL_DOC_ID = '29483122031334726'
GRAPHQL_MUTATION_NAME = 'CometMarketplaceMessageSellerMutation'

# Randomization - Delay ranges (seconds)
DELAY_AFTER_PAGE_LOAD = (2.0, 5.0)
DELAY_BEFORE_CLICK = (0.3, 0.8)
DELAY_AFTER_DIALOG_OPEN = (1.0, 3.0)
DELAY_BEFORE_SEND = (0.5, 2.0)
DELAY_BETWEEN_MESSAGES = (30.0, 120.0)

# Typing speed (milliseconds between keystrokes)
TYPING_DELAY_MIN = 50
TYPING_DELAY_MAX = 150

# Scroll amounts (pixels)
SCROLL_AMOUNT_MIN = 100
SCROLL_AMOUNT_MAX = 500

# Rate limits
MAX_MESSAGES_PER_DAY = 30
MAX_MESSAGES_PER_HOUR = 5
