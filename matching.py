import csv
import json
from dataclasses import dataclass, asdict
from typing import List, Dict, Tuple, Optional, Set
from collections import defaultdict
import math
import os
import sys
import platform

@dataclass
class Person:
    """Represents a participant in the gala"""
    name: str
    email: str
    year: str
    gender: str  # Female or Male
    mbti: str  # Full MBTI type
    wucc_member: bool  # True if WUCC member
    wucc_role: Optional[str]  # Role if member
    dance_partner: Optional[str]  # Name of partner if coming with one
    hobbies: str
    matched: bool = False
    match_id: Optional[str] = None
    do_not_match: bool = False

class MatchingEngine:
    def __init__(self, csv_file: str):
        self.people: List[Person] = []
        self.load_csv(csv_file)
        self.matches: List[Tuple[Person, Person]] = []
        self.unmatched: List[Tuple[Person, str]] = []
        
    def load_csv(self, csv_file: str):
        """Load and parse the RSVP CSV file"""
        with open(csv_file, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            seen_emails = set()
            
            for row in reader:
                email = row.get('Your Wustl Email', '').strip()
                
                # Skip duplicates (keep first entry)
                if email and email in seen_emails:
                    continue
                if email:
                    seen_emails.add(email)
                
                # Parse WUCC membership
                wucc_column = row.get('Are you a WUCC member? If so, provide your department in 其他/other!', '').strip()
                is_wucc = wucc_column.lower() not in ['no', '']
                
                # Parse dance partner field
                dance_partner_column = row.get('Are you coming with your dance partner? (i.e. couple only) If so, provide their FULL NAME in 其他/other !', '').strip()
                has_partner = dance_partner_column.lower() not in ['no', 'no,', ''] and 'not match' not in dance_partner_column.lower()
                partner_name = dance_partner_column if has_partner else None
                
                # Check if person wants exclusion
                do_not_match = 'do not match' in dance_partner_column.lower()
                
                # Parse MBTI
                mbti = row.get('Your MBTI', '').strip().upper()
                if mbti and len(mbti) != 4:
                    mbti = None
                
                person = Person(
                    name=row.get('Your Name (英文+中文)', '').strip(),
                    email=email,
                    year=row.get('Your Year', '').strip(),
                    gender=row.get('Your Gender', '').strip(),
                    mbti=mbti,
                    wucc_member=is_wucc,
                    wucc_role=wucc_column if is_wucc else None,
                    dance_partner=partner_name,
                    hobbies=row.get('Any 兴趣爱好/空闲时候喜欢做的事？', '').strip(),
                    do_not_match=do_not_match
                )
                
                self.people.append(person)
    
    def get_mbti_dimension(self, mbti: str, dimension: int) -> Optional[str]:
        """Extract dimension from MBTI (0=E/I, 1=S/N, 2=T/F, 3=J/P)"""
        if not mbti or len(mbti) != 4:
            return None
        return mbti[dimension]
    
    def calculate_score(self, person1: Person, person2: Person) -> float:
        """
        Calculate compatibility score between two people.
        Priorities (weighted):
        1. Hobbies/Interests (40 points max)
        2. E/I complementary MBTI (25 points max)
        3. WUCC/non-WUCC mixed (20 points max)
        4. Gender compatibility (15 points max - soft constraint)
        """
        score = 0.0

        # 1. Hobbies/Interests similarity (highest priority - 40 points)
        hobbies_score = 0
        if person1.hobbies and person2.hobbies:
            # Simple keyword overlap scoring
            p1_words = set(person1.hobbies.lower().split())
            p2_words = set(person2.hobbies.lower().split())
            common_words = p1_words.intersection(p2_words)
            if common_words:
                # More common words = higher score
                overlap_ratio = len(common_words) / max(len(p1_words), len(p2_words))
                hobbies_score = min(40, overlap_ratio * 40)
        score += hobbies_score

        # 2. MBTI E/I complementary (25 points)
        mbti_score = 0
        e_i_1 = self.get_mbti_dimension(person1.mbti, 0)
        e_i_2 = self.get_mbti_dimension(person2.mbti, 0)

        if e_i_1 and e_i_2:
            if (e_i_1 == 'E' and e_i_2 == 'I') or (e_i_1 == 'I' and e_i_2 == 'E'):
                mbti_score = 25  # Perfect complementary
            elif e_i_1 == e_i_2:
                mbti_score = 10  # Same type, still decent
        elif e_i_1 or e_i_2:
            mbti_score = 5  # One has MBTI, gets small bonus
        score += mbti_score

        # 3. WUCC membership mixing (20 points)
        wucc_score = 0
        if person1.wucc_member != person2.wucc_member:
            wucc_score = 20  # Strong bonus for mixed match
        elif not person1.wucc_member and not person2.wucc_member:
            wucc_score = 5  # Slight penalty for both non-members
        score += wucc_score

        # 4. Gender compatibility (soft constraint - 15 points)
        gender_score = 0
        if person1.gender != person2.gender:
            gender_score = 15  # Opposite gender preferred
        # Same gender still gets some points (not zero)
        score += gender_score

        return score
    
    def is_valid_pair(self, person1: Person, person2: Person) -> bool:
        """Check if two people can be matched"""
        # Cannot match same person
        if person1.email == person2.email:
            return False
        
        # Cannot match if either opted out
        if person1.do_not_match or person2.do_not_match:
            return False
        
        # Cannot match if either has a dance partner
        if person1.dance_partner or person2.dance_partner:
            return False
        
        # Already matched
        if person1.matched or person2.matched:
            return False
        
        return True
    
    def run_matching(self) -> None:
        """Run the matching algorithm with guaranteed matching"""
        # Phase 1: High-quality matches (score >= 30)
        candidates = []
        
        for i, p1 in enumerate(self.people):
            # Skip people who specified dance partners - they will be unmatched
            if p1.dance_partner or p1.do_not_match or p1.matched:
                continue
            for j, p2 in enumerate(self.people):
                if j <= i or p2.dance_partner or p2.do_not_match or p2.matched:
                    continue
                
                if self.is_valid_pair(p1, p2):
                    score = self.calculate_score(p1, p2)
                    if score >= 30:  # Only consider reasonably good matches
                        candidates.append((score, p1, p2))
        
        # Sort by score descending and match greedily
        candidates.sort(reverse=True, key=lambda x: x[0])
        
        for score, p1, p2 in candidates:
            if not p1.matched and not p2.matched:
                p1.matched = True
                p2.matched = True
                p1.match_id = p2.email
                p2.match_id = p1.email
                self.matches.append((p1, p2, score))
        
        # Phase 2: Fallback matching for remaining people
        remaining = [p for p in self.people if not p.matched and not p.do_not_match and not p.dance_partner]
        
        # Pair remaining people randomly but try to optimize gender balance
        while len(remaining) >= 2:
            p1 = remaining.pop(0)
            
            # Find best available match among remaining
            best_score = -1
            best_match = None
            
            for p2 in remaining:
                if not p2.matched:
                    score = self.calculate_score(p1, p2)
                    if score > best_score:
                        best_score = score
                        best_match = p2
            
            if best_match:
                p1.matched = True
                best_match.matched = True
                p1.match_id = best_match.email
                best_match.match_id = p1.email
                self.matches.append((p1, best_match, best_score))
                remaining.remove(best_match)
        
        # Phase 3: Handle odd number of people (if any)
        if len(remaining) == 1:
            # This shouldn't happen with even total, but just in case
            p = remaining[0]
            self.unmatched.append((p, "Odd number of participants - no match available"))
        
        # Collect unmatched people
        for person in self.people:
            if not person.matched:
                if person.do_not_match:
                    reason = "Opted out of matching"
                elif person.dance_partner:
                    reason = f"Has dance partner: {person.dance_partner}"
                else:
                    reason = "No compatible match found"
                self.unmatched.append((person, reason))
    
    def generate_results_csv(self, output_file: str = "matching_results.csv") -> str:
        """Generate CSV with matched pairs"""
        try:
            with open(output_file, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.writer(f)
                writer.writerow([
                    'Person 1 Name', 'Person 1 Email', 'Person 1 Gender', 'Person 1 MBTI',
                    'Person 1 WUCC Member', 'Person 1 Hobbies',
                    'Person 2 Name', 'Person 2 Email', 'Person 2 Gender', 'Person 2 MBTI',
                    'Person 2 WUCC Member', 'Person 2 Hobbies',
                    'Compatibility Score'
                ])
                
                for p1, p2, score in self.matches:
                    writer.writerow([
                        p1.name, p1.email, p1.gender, p1.mbti or 'N/A',
                        'Yes' if p1.wucc_member else 'No', p1.hobbies,
                        p2.name, p2.email, p2.gender, p2.mbti or 'N/A',
                        'Yes' if p2.wucc_member else 'No', p2.hobbies,
                        f"{score:.1f}"
                    ])
        except PermissionError:
            print(f"⚠ WARNING: Cannot write to {output_file}")
            print(f"  → Close {output_file} if it's open in Excel and try again")
            return None
        
        return output_file
    
    def generate_unmatched_csv(self, output_file: str = "unmatched.csv") -> str:
        """Generate CSV with unmatched people and reasons"""
        try:
            with open(output_file, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.writer(f)
                writer.writerow(['Name', 'Email', 'Gender', 'MBTI', 'WUCC Member', 'Reason'])
                
                for person, reason in self.unmatched:
                    writer.writerow([
                        person.name, person.email, person.gender,
                        person.mbti or 'N/A',
                        'Yes' if person.wucc_member else 'No',
                        reason
                    ])
        except PermissionError:
            print(f"⚠ WARNING: Cannot write to {output_file}")
            print(f"  → Close {output_file} if it's open in Excel and try again")
            return None
        
        return output_file
    
    def print_report(self) -> None:
        """Print a text report of the matching results"""
        total = len(self.people)
        matched = len(self.matches) * 2
        unmatched = len(self.unmatched)
        
        print("\n" + "="*60)
        print("WUCC GALA MATCHING REPORT")
        print("="*60)
        print(f"\nTotal Participants: {total}")
        print(f"Successfully Matched: {matched} ({matched*100//total}%)")
        print(f"Unmatched: {unmatched} ({unmatched*100//total}%)")
        
        # Gender breakdown
        females = sum(1 for p in self.people if p.gender == 'Female')
        males = sum(1 for p in self.people if p.gender == 'Male')
        print(f"\nGender Breakdown:")
        print(f"  Females: {females}")
        print(f"  Males: {males}")
        
        # WUCC membership breakdown
        wucc_total = sum(1 for p in self.people if p.wucc_member)
        print(f"\nWUCC Membership:")
        print(f"  WUCC Members: {wucc_total}")
        print(f"  Non-Members: {total - wucc_total}")
        
        # MBTI breakdown
        e_count = sum(1 for p in self.people if p.mbti and p.mbti[0] == 'E')
        i_count = sum(1 for p in self.people if p.mbti and p.mbti[0] == 'I')
        unknown_mbti = sum(1 for p in self.people if not p.mbti)
        print(f"\nMBTI E/I Distribution:")
        print(f"  Extroverts (E): {e_count}")
        print(f"  Introverts (I): {i_count}")
        print(f"  Unknown MBTI: {unknown_mbti}")
        
        # Match quality
        if self.matches:
            scores = [score for _, _, score in self.matches]
            avg_score = sum(scores) / len(scores)
            min_score = min(scores)
            max_score = max(scores)
            print(f"\nMatch Quality:")
            print(f"  Average Score: {avg_score:.1f}")
            print(f"  Min Score: {min_score:.1f}")
            print(f"  Max Score: {max_score:.1f}")
        
        # WUCC x non-WUCC mixed matches
        mixed_matches = sum(1 for p1, p2, _ in self.matches if p1.wucc_member != p2.wucc_member)
        print(f"\nWUCC x Non-WUCC Mixed Matches: {mixed_matches}/{len(self.matches)}")
        
        # E/I complementary matches
        ei_matches = sum(1 for p1, p2, _ in self.matches 
                         if p1.mbti and p2.mbti and 
                         ((p1.mbti[0] == 'E' and p2.mbti[0] == 'I') or
                          (p1.mbti[0] == 'I' and p2.mbti[0] == 'E')))
        print(f"E/I Complementary Matches: {ei_matches}/{len(self.matches)}")
        
        if self.unmatched:
            print(f"\nTop Unmatched Reasons:")
            reasons = defaultdict(int)
            for _, reason in self.unmatched:
                reasons[reason] += 1
            for reason, count in sorted(reasons.items(), key=lambda x: x[1], reverse=True):
                print(f"  - {reason}: {count}")
        
        print("\n" + "="*60 + "\n")

def open_in_excel(file_path: str) -> None:
    """Open a CSV file in Excel (Windows only)"""
    try:
        if platform.system() == "Windows":
            os.startfile(file_path)
        else:
            print(f"To view: {file_path}")
    except Exception as e:
        print(f"Could not open {file_path}: {e}")

def main():
    import sys
    
    csv_file = "WUCC Gala RSVP.csv"
    if len(sys.argv) > 1:
        csv_file = sys.argv[1]
    
    print(f"Loading data from {csv_file}...")
    engine = MatchingEngine(csv_file)
    
    print(f"Loaded {len(engine.people)} participants")
    print("Running matching algorithm...")
    engine.run_matching()
    
    print(f"Generated {len(engine.matches)} matches")
    print("Generating output files...\n")
    
    results_file = engine.generate_results_csv("matching_results.csv")
    unmatched_file = engine.generate_unmatched_csv("unmatched.csv")
    
    if results_file:
        print(f"✓ Results saved to {results_file}")
    if unmatched_file:
        print(f"✓ Unmatched people saved to {unmatched_file}")
    
    if not (results_file and unmatched_file):
        print("\n⚠ CLOSE THE EXCEL FILES AND RUN AGAIN")
        return
    
    engine.print_report()
    
    # Open files in Excel
    print("Opening files in Excel...\n")
    if results_file:
        open_in_excel(results_file)
    if unmatched_file:
        open_in_excel(unmatched_file)

if __name__ == "__main__":
    main()
