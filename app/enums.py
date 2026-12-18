from enum import Enum

class FeedbackCategory(str, Enum):
    PRODUCT_QUALITY = "Product Quality"
    DELIVERY_SHIPPING = "Delivery & Shipping"
    PRICING_VALUE = "Pricing & Value"
    CUSTOMER_SERVICE = "Customer Service"
    RETURNS_REFUNDS = "Returns & Refunds"
    PACKAGING = "Packaging"
    PRODUCT_DESCRIPTION_ACCURACY = "Product Description Accuracy"
    APP_WEBSITE_EXPERIENCE = "App/Website Experience"
    AUTHENTICITY_COUNTERFEIT_CONCERNS = "Authenticity/Counterfeit Concerns"
    GENERAL_PRAISE_COMPLAINT = "General Praise/Complaint"
    UNKNOWN = "Unknown"


class Sentiment(str, Enum):
    POSITIVE = "positive"
    NEGATIVE = "negative"
    NEUTRAL = "neutral"
    UNKNOWN = "unknown"


