# Allowed interests (dropdown list)
ALLOWED_INTERESTS = [
    "music", "travel", "movies", "sports", "reading", "cooking",
    "gaming", "photography", "fitness", "art", "technology", "dance",
]

# Subscription types
GENERAL = "general"
PREMIUM = "premium"

# Interest limits
GENERAL_MAX_INTERESTS = 3
PREMIUM_MAX_INTERESTS = 10

# Page size limits
GENERAL_DEFAULT_PAGE_SIZE = 10
GENERAL_MAX_PAGE_SIZE = 10
PREMIUM_DEFAULT_PAGE_SIZE = 20
PREMIUM_MAX_PAGE_SIZE = 50

# Text length limits
LOCATION_MIN_LENGTH = 2
LOCATION_MAX_LENGTH = 150
NAME_MIN_LENGTH = 2
NAME_MAX_LENGTH = 100

# Recommendations
RECOMMENDATION_MIN_LIMIT = 1
RECOMMENDATION_MAX_LIMIT = 20
RECOMMENDATION_DEFAULT_LIMIT = 10
SHARED_INTEREST_POINTS = 2     # score = 2 x shared interests
LOCATION_MATCH_POINTS = 3      # + 3 x location match

REASON_INTERESTS = "Shared interests"
REASON_LOCATION = "Same location"
REASON_BOTH = "Shared interests and same location"

# Messages
MSG_PREMIUM_ONLY = "This feature is available only for premium users"
MSG_PROFILE_NOT_FOUND = "User profile not found"
MSG_LOCATION_LENGTH = f"Location must be {LOCATION_MIN_LENGTH}-{LOCATION_MAX_LENGTH} characters"
MSG_NAME_LENGTH = f"Name must be {NAME_MIN_LENGTH}-{NAME_MAX_LENGTH} characters"
MSG_COORDINATES_TOGETHER = "Latitude and longitude must be sent together"
MSG_LATITUDE_RANGE = "Latitude must be between -90 and 90"
MSG_LONGITUDE_RANGE = "Longitude must be between -180 and 180"
MSG_LOCATION_AND_COORDINATES = "Send location OR latitude + longitude, not both"
MSG_LOCATION_OR_COORDINATES_REQUIRED = "Send location or latitude + longitude"
MSG_INTERESTS_REQUIRED = "Select at least one interest"
MSG_INTERESTS_DUPLICATE = "Duplicate interests are not allowed"
MSG_INTEREST_INVALID = "Interest is not in the allowed list"
MSG_INTERESTS_TOO_MANY = "Too many interests for your subscription"
MSG_PAGE_SIZE_INVALID = "page_size is outside the limit for your subscription"
MSG_NO_RECOMMENDATIONS = "No recommendations found yet"
MSG_COMBINED_NOT_ALLOWED = "You cannot search location and interests together here"