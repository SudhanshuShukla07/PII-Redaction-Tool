import re
import spacy
from typing import List, Set
from src.models import PIIEntity

class PIIDetector:
    def __init__(self):
        # Load spaCy English model
        try:
            self.nlp = spacy.load("en_core_web_sm")
        except OSError:
            # Fallback if model is not linked
            import subprocess
            subprocess.run(["python", "-m", "spacy", "download", "en_core_web_sm"], check=True)
            self.nlp = spacy.load("en_core_web_sm")
            
        # Compile Regex Patterns
        self.email_pat = re.compile(r'\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b')
        
        # Phone pattern supporting +91, dashes, spaces, parentheses, etc.
        self.phone_pat = re.compile(
            r'(?:\+?\d{1,3}[-.\s]?)?\(?\d{2,4}\)?[-.\s]?\d{3,4}[-.\s]?\d{4}\b|\b\d{10}\b'
        )
        self.phone_context_kws = ["phone", "mobile", "contact", "tel", "telephone", "fax", "grievance", "call"]

        # SSN pattern
        self.ssn_pat = re.compile(r'\b\d{3}-\d{2}-\d{4}\b|\b\d{3}\s\d{2}\s\d{4}\b')
        self.ssn_context_kws = ["ssn", "social security", "sec. card", "sec#"]

        # Credit Card pattern (matches 13 to 19 digits with spaces/hyphens)
        self.cc_pat = re.compile(r'\b(?:\d{4}[-\s]?){3,4}\d{1,7}\b')

        # IP patterns
        self.ipv4_pat = re.compile(r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b')
        self.ipv6_pat = re.compile(r'\b(?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}\b')

        # Date pattern for DOB detection
        self.date_pat = re.compile(
            r'\b\d{1,2}[/-]\d{1,2}[/-]\d{4}\b|'
            r'\b\d{4}[/-]\d{1,2}[/-]\d{1,2}\b|'
            r'\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{1,2},? \d{4}\b|'
            r'\b\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{4}\b',
            re.IGNORECASE
        )
        self.dob_context_kws = ["dob", "date of birth", "birth date", "born", "birth", "d.o.b."]

        # Company suffixes regex for fallback matching
        self.company_suffix_pat = re.compile(
            r'\b[A-Z][a-zA-Z0-9&\s\.\-]{2,60}?\s(?:Limited|Ltd|Private Limited|Pvt\s*Ltd|Corporation|Corp|Incorporated|Inc|LLP|LLC|Industries|Technologies|Solutions|Enterprises|Systems|Bank|Trust)\b'
        )

        # Address patterns (streets, roads, landmarks, pin codes)
        self.pincode_pat = re.compile(r'\b[1-9][0-9]{5}\b')  # Indian PIN code
        self.address_indicators = [
            "road", "rd", "street", "st", "lane", "ln", "sector", "colony", 
            "nagar", "apartment", "apt", "building", "house", "flat", "floor", 
            "block", "district", "state", "pune", "mumbai", "delhi", "bangalore", 
            "chennai", "kolkata", "hyderabad", "gurugram", "noida", "village", "taluka", "khed"
        ]

    def luhn_check(self, num_str: str) -> bool:
        # Strip formatting
        cleaned = re.sub(r'[-\s]', '', num_str)
        if not cleaned.isdigit() or len(cleaned) < 13:
            return False
        digits = [int(d) for d in cleaned]
        odd_digits = digits[-1::-2]
        even_digits = digits[-2::-2]
        checksum = sum(odd_digits)
        for d in even_digits:
            checksum += sum(divmod(d * 2, 10))
        return checksum % 10 == 0

    def has_context(self, text: str, match_start: int, match_end: int, keywords: List[str], window: int = 50) -> bool:
        left_context = text[max(0, match_start - window):match_start].lower()
        right_context = text[match_end:min(len(text), match_end + window)].lower()
        return any(kw in left_context or kw in right_context for kw in keywords)

    def detect_emails(self, text: str) -> List[PIIEntity]:
        entities = []
        for m in self.email_pat.finditer(text):
            entities.append(PIIEntity("EMAIL", m.group(), m.start(), m.end()))
        return entities

    def detect_phones(self, text: str) -> List[PIIEntity]:
        entities = []
        for m in self.phone_pat.finditer(text):
            val = m.group()
            cleaned = re.sub(r'\D', '', val)
            
            # Bare digits check (no spaces, dashes, parentheses)
            if val.isdigit():
                # Bare digits must be exactly 10 digits and have phone context
                if len(cleaned) == 10 and self.has_context(text, m.start(), m.end(), self.phone_context_kws, window=40):
                    entities.append(PIIEntity("PHONE", val, m.start(), m.end()))
                continue
                
            # If it starts with + (e.g. +91 or +1), we accept it
            if val.startswith('+'):
                if len(cleaned) >= 7:
                    entities.append(PIIEntity("PHONE", val, m.start(), m.end()))
                continue
                
            # Otherwise (e.g. 022-68052182), require phone context for length < 10
            if len(cleaned) >= 7:
                if len(cleaned) >= 10 or self.has_context(text, m.start(), m.end(), self.phone_context_kws, window=40):
                    entities.append(PIIEntity("PHONE", val, m.start(), m.end()))
        return entities

    def detect_ssn(self, text: str) -> List[PIIEntity]:
        entities = []
        # Check standard pattern first
        for m in self.ssn_pat.finditer(text):
            entities.append(PIIEntity("SSN", m.group(), m.start(), m.end()))
            
        # Also look for 9-digit raw numbers with context
        raw_ssn_pat = re.compile(r'\b\d{9}\b')
        for m in raw_ssn_pat.finditer(text):
            if self.has_context(text, m.start(), m.end(), self.ssn_context_kws, window=40):
                entities.append(PIIEntity("SSN", m.group(), m.start(), m.end()))
        return entities

    def detect_credit_card(self, text: str) -> List[PIIEntity]:
        entities = []
        for m in self.cc_pat.finditer(text):
            val = m.group()
            if self.luhn_check(val):
                entities.append(PIIEntity("CREDIT_CARD", val, m.start(), m.end()))
        return entities

    def detect_ip_address(self, text: str) -> List[PIIEntity]:
        entities = []
        # IPv4
        for m in self.ipv4_pat.finditer(text):
            parts = m.group().split('.')
            if all(0 <= int(part) <= 255 for part in parts):
                entities.append(PIIEntity("IP_ADDRESS", m.group(), m.start(), m.end()))
        # IPv6
        for m in self.ipv6_pat.finditer(text):
            entities.append(PIIEntity("IP_ADDRESS", m.group(), m.start(), m.end()))
        return entities

    def detect_dob(self, text: str) -> List[PIIEntity]:
        entities = []
        for m in self.date_pat.finditer(text):
            # DOB MUST have contextual markers to distinguish it from business dates
            if self.has_context(text, m.start(), m.end(), self.dob_context_kws, window=50):
                entities.append(PIIEntity("DOB", m.group(), m.start(), m.end()))
        return entities

    def detect_names(self, doc) -> List[PIIEntity]:
        entities = []
        for ent in doc.ents:
            if ent.label_ == "PERSON":
                val = ent.text.strip()
                # Clean up punctuation and reject short or lowercase-first tokens
                if len(val) < 3 or not val[0].isupper():
                    continue
                # Skip words that look like company suffixes or numbers
                if any(suffix in val for suffix in ["Limited", "Ltd", "Corp", "Inc"]):
                    continue
                entities.append(PIIEntity("PERSON", ent.text, ent.start_char, ent.end_char))
        return entities

    def detect_companies(self, doc, text: str) -> List[PIIEntity]:
        entities = []
        # 1. spaCy ORG label
        for ent in doc.ents:
            if ent.label_ == "ORG":
                val = ent.text.strip()
                if len(val) < 3:
                    continue
                # Skip simple words like 'Company', 'Board', etc. unless they have suffixes
                if val.lower() in ["company", "board", "promoters", "directors", "rupees", "equity shares", "sebi", "bse", "nse"]:
                    continue
                entities.append(PIIEntity("COMPANY", ent.text, ent.start_char, ent.end_char))
                
        # 2. Suffix regex matcher
        for m in self.company_suffix_pat.finditer(text):
            entities.append(PIIEntity("COMPANY", m.group(), m.start(), m.end()))
            
        return entities

    def detect_addresses(self, doc, text: str) -> List[PIIEntity]:
        entities = []
        
        # 1. spaCy GPE/LOC/FAC matches with surrounding address clues
        for ent in doc.ents:
            if ent.label_ in ["GPE", "LOC", "FAC"]:
                # Check if it has address indicators in the neighborhood
                if self.has_context(text, ent.start_char, ent.end_char, self.address_indicators, window=60):
                    entities.append(PIIEntity("ADDRESS", ent.text, ent.start_char, ent.end_char))
                    
        # 2. Match patterns of "Number + Name + Road/Street/Nagar..."
        road_pat = re.compile(
            r'\b\d+/\d+|\b\d+,\s+[A-Za-z0-9\s,\.\-]{3,50}?\s+(?:Road|Rd|Street|St|Lane|Ln|Sector|Colony|Nagar|Marg|Bandra|Prabhadevi|Kothrud|Chakan|Taluka|Pune|Mumbai|Delhi|Bangalore)\b',
            re.IGNORECASE
        )
        for m in road_pat.finditer(text):
            entities.append(PIIEntity("ADDRESS", m.group(), m.start(), m.end()))

        # 3. Match PIN codes and extend to capture city/state
        for m in self.pincode_pat.finditer(text):
            # Check left context for city/state info
            start_idx = max(0, m.start() - 60)
            context_area = text[start_idx:m.end()]
            # If context has address keywords, extract the whole area
            if any(ind in context_area.lower() for ind in self.address_indicators):
                # Clean up bounds: start from a sensible word boundary
                clean_start = m.start() - len(context_area) + context_area.lower().find(self.address_indicators[0]) # approx
                # Actually, simpler: mark the pin code itself, or mark the preceding 40-50 chars as address if relevant
                # Let's extract from the start of the first matched indicator in that context area to the end of the pin code
                found_indices = [context_area.lower().find(ind) for ind in self.address_indicators if context_area.lower().find(ind) != -1]
                if found_indices:
                    first_ind_pos = min(found_indices)
                    entities.append(PIIEntity("ADDRESS", text[start_idx + first_ind_pos : m.end()], start_idx + first_ind_pos, m.end()))
                else:
                    entities.append(PIIEntity("ADDRESS", m.group(), m.start(), m.end()))

        return entities

    def merge_adjacent_addresses(self, entities: List[PIIEntity], text: str) -> List[PIIEntity]:
        addresses = [e for e in entities if e.pii_type == "ADDRESS"]
        others = [e for e in entities if e.pii_type != "ADDRESS"]
        
        if not addresses:
            return entities
            
        addresses = sorted(addresses, key=lambda e: e.start)
        merged = []
        current = addresses[0]
        
        for next_ent in addresses[1:]:
            gap = text[current.end:next_ent.start]
            gap_clean = gap.strip().lower()
            # Accept a gap if it is short and contains only spaces, punctuation, and connectors (e.g. 'and', 'or', 'in')
            is_connector = len(gap) <= 25 and (not gap_clean or all(c in " ,-\n\r\t;/andor" for c in gap_clean))
            
            if is_connector:
                new_start = current.start
                new_end = max(current.end, next_ent.end)
                current = PIIEntity("ADDRESS", text[new_start:new_end], new_start, new_end)
            else:
                merged.append(current)
                current = next_ent
        merged.append(current)
        
        return sorted(others + merged, key=lambda e: e.start)

    def resolve_overlaps(self, entities: List[PIIEntity]) -> List[PIIEntity]:
        # Sort by start offset ascending, then end offset descending (longest match first)
        sorted_entities = sorted(entities, key=lambda e: (e.start, -e.end))
        resolved = []
        for ent in sorted_entities:
            # Check if this ent overlaps with any already selected
            overlap = False
            for r_ent in resolved:
                if max(ent.start, r_ent.start) < min(ent.end, r_ent.end):
                    overlap = True
                    break
            if not overlap:
                resolved.append(ent)
        return sorted(resolved, key=lambda e: e.start)

    def detect(self, text: str) -> List[PIIEntity]:
        if not text.strip():
            return []
            
        doc = self.nlp(text)
        
        all_entities = []
        all_entities.extend(self.detect_emails(text))
        all_entities.extend(self.detect_phones(text))
        all_entities.extend(self.detect_ssn(text))
        all_entities.extend(self.detect_credit_card(text))
        all_entities.extend(self.detect_ip_address(text))
        all_entities.extend(self.detect_dob(text))
        all_entities.extend(self.detect_names(doc))
        all_entities.extend(self.detect_companies(doc, text))
        all_entities.extend(self.detect_addresses(doc, text))
        
        # Filter overlapping or nested spans
        resolved = self.resolve_overlaps(all_entities)
        resolved = self.merge_adjacent_addresses(resolved, text)
        return resolved
