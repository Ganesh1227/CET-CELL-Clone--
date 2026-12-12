"""
management/commands/seed_data.py
=================================
python manage.py seed_data           # seed
python manage.py seed_data --flush   # wipe + re-seed

Creates:
  • 1 Django superuser  admin / admin123
  • 10 mock tests, each with 4 subjects and 100 questions total
    (30 Math + 30 Aptitude + 20 English + 20 Computer)
"""

import random
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.db import transaction
from exam.models import Test, Subject, Question, Option, StudentProfile

# ─────────────────────────────────────────────────────────────────────────────
# Question Banks
# ─────────────────────────────────────────────────────────────────────────────

MATH_BANK = [
    {"text": "What is the value of √(144)?", "opts": ["12","14","11","13"], "ans": 0},
    {"text": "If 2x + 5 = 17, find x.", "opts": ["6","5","7","4"], "ans": 0},
    {"text": "The LCM of 8, 12 and 16 is:", "opts": ["48","24","32","96"], "ans": 0},
    {"text": "What is the HCF of 36 and 48?", "opts": ["12","6","18","24"], "ans": 0},
    {"text": "The sum of angles in a triangle is:", "opts": ["180°","360°","90°","270°"], "ans": 0},
    {"text": "What is 15% of 400?", "opts": ["60","40","80","50"], "ans": 0},
    {"text": "Evaluate: 3³ + 4²", "opts": ["43","37","53","49"], "ans": 0},
    {"text": "A = πr². If r = 7 cm (π = 22/7), find A.", "opts": ["154 cm²","44 cm²","49 cm²","22 cm²"], "ans": 0},
    {"text": "What is the probability of getting a Head in a coin toss?", "opts": ["1/2","1/3","1/4","1"], "ans": 0},
    {"text": "If log₁₀(1000) = x, find x.", "opts": ["3","2","4","10"], "ans": 0},
    {"text": "Roots of x² - 7x + 12 = 0 are:", "opts": ["3 and 4","2 and 6","1 and 12","5 and 2"], "ans": 0},
    {"text": "What is the derivative of 5x³?", "opts": ["15x²","5x²","15x","10x²"], "ans": 0},
    {"text": "∫(3x²)dx = ?", "opts": ["x³ + C","3x + C","x² + C","6x + C"], "ans": 0},
    {"text": "Sum of first 10 natural numbers:", "opts": ["55","50","45","60"], "ans": 0},
    {"text": "In how many ways can 4 books be arranged on a shelf?", "opts": ["24","12","48","16"], "ans": 0},
    {"text": "What is sin(90°)?", "opts": ["1","0","√3/2","1/2"], "ans": 0},
    {"text": "The median of {3, 7, 1, 9, 5} is:", "opts": ["5","7","3","6"], "ans": 0},
    {"text": "A right triangle has legs 3 cm and 4 cm. Hypotenuse = ?", "opts": ["5 cm","7 cm","6 cm","8 cm"], "ans": 0},
    {"text": "What is the value of tan(45°)?", "opts": ["1","0","√3","1/√3"], "ans": 0},
    {"text": "Simplify: (a² - b²) / (a - b)", "opts": ["a + b","a - b","a² + b²","2a"], "ans": 0},
    {"text": "Find the 10th term of AP: 5, 10, 15, ...", "opts": ["50","45","55","40"], "ans": 0},
    {"text": "What is 7! (7 factorial)?", "opts": ["5040","720","40320","120"], "ans": 0},
    {"text": "If P(A) = 0.4, find P(A')?", "opts": ["0.6","0.4","0.8","0.2"], "ans": 0},
    {"text": "The value of ⁸C₂ is:", "opts": ["28","56","8","16"], "ans": 0},
    {"text": "What is the perimeter of a square with side 9 cm?", "opts": ["36 cm","18 cm","27 cm","45 cm"], "ans": 0},
    {"text": "Which of these is NOT a prime number?", "opts": ["9","7","11","13"], "ans": 0},
    {"text": "Evaluate: 2⁵ × 2³", "opts": ["256","128","64","512"], "ans": 0},
    {"text": "Mode of {4, 4, 5, 6, 4, 7} is:", "opts": ["4","5","6","7"], "ans": 0},
    {"text": "Distance between (0,0) and (6,8):", "opts": ["10","8","14","12"], "ans": 0},
    {"text": "Volume of cube with side 3 cm:", "opts": ["27 cm³","9 cm³","18 cm³","81 cm³"], "ans": 0},
]

APTITUDE_BANK = [
    {"text": "A is twice as old as B. 5 years ago A was 3× B's age. A's age now:", "opts": ["20","25","30","15"], "ans": 0},
    {"text": "A can do a job in 12 days, B in 18 days. Together they finish in:", "opts": ["7.2 days","15 days","10 days","6 days"], "ans": 0},
    {"text": "A train 200 m long passes a pole in 10 s. Speed:", "opts": ["72 km/h","60 km/h","80 km/h","54 km/h"], "ans": 0},
    {"text": "A shopkeeper marks 50% above cost and gives 20% discount. Profit %:", "opts": ["20%","25%","30%","10%"], "ans": 0},
    {"text": "Walking at 3/4 of usual speed, a man is 20 min late. Usual time:", "opts": ["60 min","40 min","80 min","45 min"], "ans": 0},
    {"text": "Simple interest on ₹8000 at 10% p.a. for 3 years:", "opts": ["₹2400","₹2000","₹3200","₹1600"], "ans": 0},
    {"text": "Next term in series: 2, 5, 10, 17, 26, ?", "opts": ["37","35","38","40"], "ans": 0},
    {"text": "In a class of 50, 30 like Math, 20 like Science, 10 like both. Neither:", "opts": ["10","15","5","20"], "ans": 0},
    {"text": "Odd one out: 8, 27, 64, 100, 125", "opts": ["100","27","64","125"], "ans": 0},
    {"text": "A sum doubles at simple interest in 10 years. Rate:", "opts": ["10%","5%","20%","8%"], "ans": 0},
    {"text": "If BOAT = 2,15,1,20, then SHIP = ?", "opts": ["19,8,9,16","18,8,9,16","19,7,9,16","20,8,9,16"], "ans": 0},
    {"text": "Ratio of ages of A and B is 3:5. After 10 years the ratio is 5:7. A's age:", "opts": ["15","18","20","12"], "ans": 0},
    {"text": "Cistern filled in 6 h, emptied in 9 h. Time to fill with both:", "opts": ["18 h","12 h","9 h","27 h"], "ans": 0},
    {"text": "Speed of boat in still water 15 km/h, stream 3 km/h. Upstream speed:", "opts": ["12 km/h","18 km/h","9 km/h","15 km/h"], "ans": 0},
    {"text": "Average of 5 numbers is 40. Average of 3 is 36. Average of remaining 2:", "opts": ["46","44","48","42"], "ans": 0},
    {"text": "Ram is 15th from left, 10th from right. Total students:", "opts": ["24","25","23","26"], "ans": 0},
    {"text": "Find missing: 1, 4, 9, 16, 25, _", "opts": ["36","49","30","35"], "ans": 0},
    {"text": "₹12000 is divided in ratio 3:4:5 among A, B, C. B's share:", "opts": ["₹4000","₹3000","₹5000","₹4800"], "ans": 0},
    {"text": "Cost price 75% of selling price. Profit %:", "opts": ["33.33%","25%","40%","20%"], "ans": 0},
    {"text": "Compound interest on ₹5000 at 10% p.a. for 2 years:", "opts": ["₹1050","₹1000","₹500","₹1500"], "ans": 0},
    {"text": "X walks 5 km north, then 12 km east. Straight distance from start:", "opts": ["13 km","17 km","15 km","10 km"], "ans": 0},
    {"text": "If MANGO = 13,1,14,7,15, then GRAPE = ?", "opts": ["7,18,1,16,5","8,18,1,16,5","7,17,1,16,5","7,18,1,15,5"], "ans": 0},
    {"text": "Which fraction is greatest? 3/5, 4/7, 7/11, 2/3", "opts": ["2/3","3/5","4/7","7/11"], "ans": 0},
    {"text": "P is Q's brother. R is Q's mother. S is R's father. How is P related to S?", "opts": ["Grandson","Son","Nephew","Brother"], "ans": 0},
    {"text": "A clock shows 3:15. Angle between hands:", "opts": ["7.5°","22.5°","15°","0°"], "ans": 0},
    {"text": "Next in: AZ, BY, CX, DW, _", "opts": ["EV","EW","FV","EU"], "ans": 0},
    {"text": "The product of two numbers is 1575, ratio 7:9. Larger number:", "opts": ["45","35","63","42"], "ans": 0},
    {"text": "A runs 40% faster than B. B takes 35 min to cover a distance. A takes:", "opts": ["25 min","28 min","20 min","30 min"], "ans": 0},
    {"text": "How many Sundays in Jan 2023? (Jan 1, 2023 = Sunday)", "opts": ["5","4","6","3"], "ans": 0},
    {"text": "In a 100 m race, A beats B by 10 m. If B's speed is 9 m/s, time A takes:", "opts": ["10 s","11.1 s","9 s","10.5 s"], "ans": 0},
]

ENGLISH_BANK = [
    {"text": "Synonym of 'EPHEMERAL':", "opts": ["Transient","Eternal","Permanent","Ancient"], "ans": 0},
    {"text": "Antonym of 'LUCID':", "opts": ["Obscure","Clear","Bright","Vivid"], "ans": 0},
    {"text": "Correct sentence:", "opts": ["Neither he nor I was present.","Neither he nor I were present.","Neither him nor me was present.","Neither he nor me is present."], "ans": 0},
    {"text": "Passive voice: 'The manager approved the proposal.'", "opts": ["The proposal was approved by the manager.","The proposal is approved by the manager.","The proposal has approved by the manager.","The proposal approved by the manager."], "ans": 0},
    {"text": "Idiom 'Burn the midnight oil' means:", "opts": ["Work late at night","Waste fuel","Be reckless","Start a fire"], "ans": 0},
    {"text": "Correct spelling:", "opts": ["Privilege","Priviledge","Privelege","Privelage"], "ans": 0},
    {"text": "Plural of 'Crisis':", "opts": ["Crises","Crisises","Crisis","Crisissies"], "ans": 0},
    {"text": "Fill in: She is good ___ mathematics.", "opts": ["at","in","with","of"], "ans": 0},
    {"text": "One word for 'A cure for all diseases':", "opts": ["Panacea","Plague","Antidote","Elixir"], "ans": 0},
    {"text": "Figure of speech in 'The pen is mightier than the sword':", "opts": ["Metaphor","Simile","Personification","Hyperbole"], "ans": 0},
    {"text": "Correct article: She is ___ European.", "opts": ["a","an","the","—"], "ans": 0},
    {"text": "Indirect speech: He said, 'I am going to Delhi tomorrow.'", "opts": ["He said he was going to Delhi the next day.","He said he is going to Delhi tomorrow.","He said he went to Delhi the next day.","He told he was going to Delhi tomorrow."], "ans": 0},
    {"text": "Antonym of 'OPAQUE':", "opts": ["Transparent","Dense","Dark","Thick"], "ans": 0},
    {"text": "Present perfect of: 'I complete my assignment.'", "opts": ["I have completed my assignment.","I has completed my assignment.","I completed my assignment.","I had complete my assignment."], "ans": 0},
    {"text": "Which is a conjunction: 'He is poor but honest.'", "opts": ["but","He","poor","honest"], "ans": 0},
    {"text": "Meaning of 'In the nick of time':", "opts": ["Just in time","Very late","Too early","By mistake"], "ans": 0},
    {"text": "Collective noun for 'fish':", "opts": ["Shoal","Herd","Pack","Flock"], "ans": 0},
    {"text": "Homophone of 'Write':", "opts": ["Right","Rite","Wright","All of these"], "ans": 3},
    {"text": "The word 'Gregarious' means:", "opts": ["Sociable","Lonely","Aggressive","Clever"], "ans": 0},
    {"text": "Correct sentence:", "opts": ["He doesn't know anything.","He don't know anything.","He doesn't knows anything.","He doesn't knew anything."], "ans": 0},
]

COMPUTER_BANK = [
    {"text": "Which is NOT an OOP language?", "opts": ["C","Java","Python","C++"], "ans": 0},
    {"text": "Full form of CPU:", "opts": ["Central Processing Unit","Core Processing Unit","Central Program Unit","Computer Processing Unit"], "ans": 0},
    {"text": "Data structure following LIFO:", "opts": ["Stack","Queue","Array","Linked List"], "ans": 0},
    {"text": "Time complexity of Binary Search:", "opts": ["O(log n)","O(n)","O(n²)","O(1)"], "ans": 0},
    {"text": "OSI layer responsible for routing:", "opts": ["Network","Transport","Data Link","Application"], "ans": 0},
    {"text": "SQL stands for:", "opts": ["Structured Query Language","Simple Query Language","Standard Query Language","Structured Queue Language"], "ans": 0},
    {"text": "Property of a primary key:", "opts": ["Unique and Not Null","Can be Null","Can repeat","Must be integer"], "ans": 0},
    {"text": "Output of: print(type(5/2)) in Python 3:", "opts": ["<class 'float'>","<class 'int'>","<class 'double'>","Error"], "ans": 0},
    {"text": "Best average-case sorting algorithm:", "opts": ["Merge Sort","Bubble Sort","Selection Sort","Insertion Sort"], "ans": 0},
    {"text": "HTML stands for:", "opts": ["HyperText Markup Language","High Transfer Markup Language","HyperText Making Language","High Text Markup Language"], "ans": 0},
    {"text": "ACID in DBMS stands for:", "opts": ["Atomicity, Consistency, Isolation, Durability","Accuracy, Consistency, Isolation, Durability","Atomicity, Concurrency, Isolation, Dependency","Atomicity, Consistency, Integrity, Durability"], "ans": 0},
    {"text": "Non-volatile memory:", "opts": ["ROM","RAM","Cache","Register"], "ans": 0},
    {"text": "A compiler:", "opts": ["Translates entire source code at once","Translates line by line","Manages memory","Executes programs"], "ans": 0},
    {"text": "Protocol for secure web browsing:", "opts": ["HTTPS","HTTP","FTP","SMTP"], "ans": 0},
    {"text": "Python keyword to define a function:", "opts": ["def","func","function","define"], "ans": 0},
    {"text": "RAM stands for:", "opts": ["Random Access Memory","Read Access Memory","Rapid Access Memory","Remote Access Memory"], "ans": 0},
    {"text": "Binary of decimal 10:", "opts": ["1010","1100","0101","1001"], "ans": 0},
    {"text": "NOT a feature of OOP:", "opts": ["goto","Inheritance","Polymorphism","Encapsulation"], "ans": 0},
    {"text": "Java program entry point:", "opts": ["main()","start()","begin()","run()"], "ans": 0},
    {"text": "SQL JOIN is used to:", "opts": ["Combine rows from two or more tables","Delete records","Insert records","Sort records"], "ans": 0},
]

SUBJECT_BANKS = {
    'MATH':     MATH_BANK,
    'APTITUDE': APTITUDE_BANK,
    'ENGLISH':  ENGLISH_BANK,
    'COMPUTER': COMPUTER_BANK,
}

TEST_TITLES = [
    ("MCA CET 2024 — Mock Test 01 (Foundation)",     "Build your base with core concepts across all four subjects."),
    ("MCA CET 2024 — Mock Test 02 (Speed & Accuracy)", "Focus on attempting more questions within the time limit."),
    ("MCA CET 2024 — Mock Test 03 (Mixed Difficulty)", "Moderate to hard questions for thorough practice."),
    ("MCA CET 2024 — Mock Test 04 (Advanced Level)",  "Challenging questions to stress-test your preparation."),
    ("MCA CET 2024 — Mock Test 05 (Concept Based)",   "Deep conceptual questions from syllabus highlights."),
    ("MCA CET 2024 — Mock Test 06 (Time Management)", "Master 100 questions in 90 minutes with this timed drill."),
    ("MCA CET 2024 — Mock Test 07 (Revision Series)", "Best for a quick revision before the exam."),
    ("MCA CET 2024 — Mock Test 08 (Grand Rehearsal)", "Full-length simulation of actual MCA CET paper."),
    ("MCA CET 2024 — Mock Test 09 (Final Sprint)",    "Last-minute booster — cover maximum ground quickly."),
    ("MCA CET 2024 — Mock Test 10 (Full Practice)",   "Complete exam-style test covering the entire syllabus."),
]

SUBJECT_CONFIG = [
    ('Mathematical Reasoning', 'MATH',     30, 1),
    ('Aptitude',               'APTITUDE', 30, 2),
    ('English',                'ENGLISH',  20, 3),
    ('Computer',               'COMPUTER', 20, 4),
]


class Command(BaseCommand):
    help = 'Seed 10 MCA CET mock tests with 100 questions each'

    def add_arguments(self, parser):
        parser.add_argument('--flush', action='store_true', help='Delete all existing data first')

    def handle(self, *args, **opts):
        if opts['flush']:
            self.stdout.write('⚡ Flushing existing data...')
            Test.objects.all().delete()
            StudentProfile.objects.all().delete()
            User.objects.filter(is_superuser=False).delete()

        # Admin user
        if not User.objects.filter(username='admin').exists():
            u = User.objects.create_superuser('admin', 'admin@mcacet.com', 'admin123')
            u.first_name = 'Admin'; u.save()
            self.stdout.write(self.style.SUCCESS('✓ Superuser  admin / admin123'))
        else:
            self.stdout.write('  Superuser already exists')

        # 10 Tests
        for idx, (title, desc) in enumerate(TEST_TITLES, 1):
            if Test.objects.filter(title=title).exists():
                self.stdout.write(f'  Skipping (exists): {title}')
                continue

            with transaction.atomic():
                test = Test.objects.create(
                    title=title, description=desc,
                    duration_minutes=90, is_active=True, order=idx,
                )

                for sname, stype, q_limit, sord in SUBJECT_CONFIG:
                    subj = Subject.objects.create(
                        test=test, name=sname, subject_type=stype,
                        question_limit=q_limit, order=sord,
                    )
                    bank = SUBJECT_BANKS[stype]

                    for q_idx in range(q_limit):
                        template = bank[q_idx % len(bank)]
                        q = Question.objects.create(
                            subject=subj,
                            text=template['text'],
                            marks=1, negative_marks=0,
                            order=q_idx + 1,
                        )
                        for o_idx, opt_text in enumerate(template['opts']):
                            Option.objects.create(
                                question=q, text=opt_text,
                                is_correct=(o_idx == template['ans']),
                                order=o_idx + 1,
                            )

            self.stdout.write(self.style.SUCCESS(f'✓ Test {idx:02d}: {title} ({test.total_questions()} questions)'))

        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS('═' * 60))
        self.stdout.write(self.style.SUCCESS('  Seed complete! Run the server and open http://127.0.0.1:8000'))
        self.stdout.write(self.style.SUCCESS('  Django admin  → http://127.0.0.1:8000/admin/   admin/admin123'))
        self.stdout.write(self.style.SUCCESS('  Custom admin  → http://127.0.0.1:8000/custom-admin/'))
        self.stdout.write(self.style.SUCCESS('═' * 60))
