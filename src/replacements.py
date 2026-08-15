from faker import Faker
import re
import random

class PIIReplacer:
    def __init__(self, seed: int = 42):
        self.fake = Faker()
        # Seed Faker for reproducible test runs
        Faker.seed(seed)
        random.seed(seed)
        
        # Persistent mapping registry: (pii_type, original_value) -> synthetic_replacement
        self.registry = {}

    def _get_company_suffix(self, original: str) -> str:
        suffixes = [
            "Private Limited", "Pvt Ltd", "Pvt. Ltd.", "Limited", "Ltd", "Ltd.",
            "Corporation", "Corp", "Incorporated", "Inc", "Inc.", "LLP", "LLC", "Trust"
        ]
        for suffix in suffixes:
            if original.endswith(suffix) or f" {suffix} " in f" {original} ":
                return suffix
        return ""

    def _format_synthetic_dob(self, original: str) -> str:
        # Generate a fake birth year (say between 1960 and 2005)
        year = random.randint(1960, 2005)
        month = random.randint(1, 12)
        day = random.randint(1, 28)
        
        month_names = ["January", "February", "March", "April", "May", "June", 
                       "July", "August", "September", "October", "November", "December"]
        month_abbrs = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        
        # Check original format
        if "/" in original:
            parts = original.split("/")
            if len(parts) == 3:
                # Check if year is first
                if len(parts[0]) == 4:
                    return f"{year}/{month:02d}/{day:02d}"
                return f"{day:02d}/{month:02d}/{year}"
            return f"{day:02d}/{month:02d}/{year}"
            
        elif "-" in original:
            parts = original.split("-")
            if len(parts) == 3:
                if len(parts[0]) == 4:
                    return f"{year}-{month:02d}-{day:02d}"
                return f"{day:02d}-{month:02d}-{year}"
            return f"{day:02d}-{month:02d}-{year}"
            
        else:
            # Check for month names
            orig_lower = original.lower()
            month_name = month_names[month - 1]
            # Check if abbreviated
            is_abbr = any(abbr.lower() in orig_lower for abbr in month_abbrs) and not any(full.lower() in orig_lower for full in month_names)
            month_str = month_abbrs[month - 1] if is_abbr else month_name
            
            # Check if comma separated (e.g. August 15, 1998)
            if "," in original:
                # Check if month is first
                if original.strip()[0].isalpha():
                    return f"{month_str} {day}, {year}"
                return f"{day} {month_str}, {year}"
            else:
                if original.strip()[0].isalpha():
                    return f"{month_str} {day} {year}"
                return f"{day} {month_str} {year}"

    def get_replacement(self, pii_type: str, original: str) -> str:
        key = (pii_type, original.strip())
        if key in self.registry:
            return self.registry[key]

        replacement = ""
        orig_clean = original.strip()

        if pii_type == "EMAIL":
            # Generate fake email
            replacement = self.fake.ascii_safe_email()
            
        elif pii_type == "PHONE":
            # Maintain prefix like +91 if present
            if orig_clean.startswith("+91"):
                replacement = f"+91 {random.randint(70000, 99999)} {random.randint(10000, 99999)}"
            elif orig_clean.startswith("+"):
                # Extract country code
                cc_match = re.match(r'\+(\d{1,3})', orig_clean)
                cc = cc_match.group(1) if cc_match else "1"
                replacement = f"+{cc} {random.randint(200, 999)} {random.randint(200, 999)} {random.randint(1000, 9999)}"
            elif "-" in orig_clean:
                # Maintain dash structure
                replacement = f"022-{random.randint(2000, 9999)}-{random.randint(1000, 9999)}"
            else:
                replacement = f"{random.randint(7000000000, 9999999999)}"
                
        elif pii_type == "SSN":
            # Generate a test SSN (999 area code is reserved/never-issued)
            replacement = f"999-{random.randint(10, 99):02d}-{random.randint(1000, 9999):04d}"
            if " " in orig_clean:
                replacement = replacement.replace("-", " ")
            elif "-" not in orig_clean:
                replacement = replacement.replace("-", "")
                
        elif pii_type == "CREDIT_CARD":
            replacement = self.fake.credit_card_number()
            # If original was spaced or hyphenated, format similarly
            if " " in orig_clean:
                # chunk by 4
                chunks = [replacement[i:i+4] for i in range(0, len(replacement), 4)]
                replacement = " ".join(chunks)
            elif "-" in orig_clean:
                chunks = [replacement[i:i+4] for i in range(0, len(replacement), 4)]
                replacement = "-".join(chunks)
                
        elif pii_type == "IP_ADDRESS":
            # Safe documentation IP ranges (RFC 5737 Test-Net-1)
            replacement = f"192.0.2.{random.randint(1, 254)}"
            if ":" in orig_clean:
                # IPv6: Safe documentation prefix (2001:db8::/32)
                replacement = f"2001:db8:{random.randint(0, 65535):x}:{random.randint(0, 65535):x}::1"
                
        elif pii_type == "DOB":
            replacement = self._format_synthetic_dob(orig_clean)
            
        elif pii_type == "PERSON":
            replacement = self.fake.name()
            
        elif pii_type == "COMPANY":
            # Generate a company base and append the original suffix if possible
            suffix = self._get_company_suffix(orig_clean)
            company_base = self.fake.last_name() + " " + random.choice(["Technologies", "Enterprises", "Industries", "Solutions", "Ventures"])
            if suffix:
                # Strip suffix from orig if we can, or just append it to fake base
                replacement = f"{company_base} {suffix}"
            else:
                replacement = f"{company_base} Ltd"
                
        elif pii_type == "ADDRESS":
            # Fake address without newlines
            replacement = f"{random.randint(10, 999)}, {self.fake.street_name()}, {self.fake.city()}, {self.fake.state()} - {random.randint(110001, 850000)}"
            
        else:
            replacement = f"CONFIDENTIAL_{pii_type}"

        self.registry[key] = replacement
        return replacement
