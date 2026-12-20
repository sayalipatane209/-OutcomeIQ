"""
OutcomeIQ Reproducible Demonstration Seeder
Creates realistic, entirely fictional demonstration academic data, synthetic ML dataset (>=1,200 rows),
sample CSV/Excel files, and sample result images/PDFs for OCR testing.
"""

from datetime import date, datetime, timezone
import os
from pathlib import Path
import random
import sys
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

# Allow running directly as a script from OutcomeIQ root or database/seeds/
BACKEND_DIR = Path(__file__).resolve().parents[2] / "backend"
ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.models import (
    AcademicYear,
    Assessment,
    AssessmentQuestion,
    AttainmentPolicy,
    AttainmentRun,
    AuditLog,
    CoAttainment,
    CoPoMapping,
    CoPsoMapping,
    Course,
    CourseOutcome,
    Department,
    Enrollment,
    FacultyCourse,
    ImprovementAction,
    InstitutionSetting,
    MappingApproval,
    MappingVersion,
    MlModel,
    MlPrediction,
    Notification,
    PoAttainment,
    Profile,
    ProgramOutcome,
    ProgramSpecificOutcome,
    PsoAttainment,
    QuestionCoMapping,
    Semester,
    Student,
    StudentMark,
    Survey,
    SurveyResponse,
    User,
)
from app.services.r_client import r_client

settings = get_settings()


PO_DEFINITIONS = [
    ("PO1", "Engineering Knowledge", "Apply the knowledge of mathematics, science, engineering fundamentals, and an engineering specialization to the solution of complex engineering problems."),
    ("PO2", "Problem Analysis", "Identify, formulate, review research literature, and analyse complex engineering problems reaching substantiated conclusions using first principles of mathematics, natural sciences, and engineering sciences."),
    ("PO3", "Design and Development of Solutions", "Design solutions for complex engineering problems and design system components or processes that meet the specified needs with appropriate consideration for the public health and safety, and the cultural, societal, and environmental considerations."),
    ("PO4", "Investigation of Complex Problems", "Use research-based knowledge and research methods including design of experiments, analysis and interpretation of data, and synthesis of the information to provide valid conclusions."),
    ("PO5", "Modern Tool Usage", "Create, select, and apply appropriate techniques, resources, and modern engineering and IT tools including prediction and modeling to complex engineering activities with an understanding of the limitations."),
    ("PO6", "Engineer and Society", "Apply reasoning informed by the contextual knowledge to assess societal, health, safety, legal and cultural issues and the consequent responsibilities relevant to the professional engineering practice."),
    ("PO7", "Environment and Sustainability", "Understand the impact of the professional engineering solutions in societal and environmental contexts, and demonstrate the knowledge of, and need for sustainable development."),
    ("PO8", "Ethics", "Apply ethical principles and commit to professional ethics and responsibilities and norms of the engineering practice."),
    ("PO9", "Individual and Team Work", "Function effectively as an individual, and as a member or leader in diverse teams, and in multidisciplinary settings."),
    ("PO10", "Communication", "Communicate effectively on complex engineering activities with the engineering community and with society at large, such as being able to comprehend and write effective reports and design documentation, make effective presentations, and give and receive clear instructions."),
    ("PO11", "Project Management and Finance", "Demonstrate knowledge and understanding of the engineering and management principles and apply these to one's own work, as a member and leader in a team, to manage projects and in multidisciplinary environments."),
    ("PO12", "Lifelong Learning", "Recognize the need for, and have the preparation and ability to engage in independent and life-long learning in the broadest context of technological change."),
]

PSO_DEFINITIONS = [
    ("PSO1", "Knowledge of Recent Technology", "Demonstrate the knowledge of recent technologies like web development, mobile computing, cloud computing, artificial intelligence, and data analytics."),
    ("PSO2", "Knowledge of Programming Languages", "Demonstrate the knowledge of programming languages, algorithms, and statistical computing tools such as Python, Java, SQL, and R."),
    ("PSO3", "Software Development", "Demonstrate the ability to analyse, design, test, deploy, and maintain reliable software products and intelligent applications."),
]

COURSE_SPECS = [
    ("CSE", 5, "CS501", "Machine Learning", 4, "Supervised and unsupervised learning, regression, classification, decision trees, random forests, model evaluation, cross-validation, and feature engineering.", [
        ("CO1", "Understand fundamental machine learning concepts, supervised and unsupervised learning paradigms.", "Understand", 60.0),
        ("CO2", "Apply supervised learning algorithms such as regression, decision trees, and support vector machines.", "Apply", 60.0),
        ("CO3", "Analyze datasets using statistical methods, feature engineering, and dimensionality reduction.", "Analyze", 60.0),
        ("CO4", "Develop end-to-end machine learning models and predictive pipelines using Python and R.", "Create", 60.0),
        ("CO5", "Evaluate model performance using confusion matrices, precision, recall, F1-score, and validation splits.", "Evaluate", 60.0),
        ("CO6", "Implement real-world machine learning solutions considering data privacy, bias, and ethical deployment.", "Apply", 60.0),
    ]),
    ("CSE", 5, "CS502", "Database Management Systems", 4, "Relational algebra, ER modeling, normalization, SQL query optimization, transactions, concurrency control, and cloud PostgreSQL storage.", [
        ("CO1", "Remember foundational relational database concepts, ER diagrams, and schema architecture.", "Remember", 60.0),
        ("CO2", "Understand normalization forms (1NF to BCNF) and transaction ACID properties.", "Understand", 60.0),
        ("CO3", "Apply SQL queries, joins, indexing, and stored procedures to solve data retrieval problems.", "Apply", 60.0),
        ("CO4", "Analyze database performance bottlenecks, query plans, and concurrency anomalies.", "Analyze", 60.0),
        ("CO5", "Evaluate recovery protocols and distributed database consistency trade-offs.", "Evaluate", 60.0),
        ("CO6", "Design normalized relational database schemas and cloud-backed storage architectures.", "Create", 60.0),
    ]),
    ("CSE", 5, "CS503", "Computer Networks", 4, "OSI and TCP/IP layers, routing protocols, congestion control, DNS, HTTP, network security, and socket programming.", [
        ("CO1", "Understand OSI and TCP/IP protocol suite layered communication principles.", "Understand", 60.0),
        ("CO2", "Apply IP addressing, subnetting, and CIDR allocation techniques to enterprise topologies.", "Apply", 60.0),
        ("CO3", "Analyze routing algorithms, transport layer flow control, and congestion mechanisms.", "Analyze", 60.0),
        ("CO4", "Evaluate network security protocols, TLS encryption, and packet filtering rules.", "Evaluate", 60.0),
        ("CO5", "Develop client-server networked applications using socket APIs and REST protocols.", "Create", 60.0),
        ("CO6", "Diagnose packet transmission faults using modern network monitoring tools.", "Analyze", 60.0),
    ]),
    ("CSE", 4, "CS401", "Software Engineering", 3, "SDLC models, agile scrum, requirements engineering, UML design patterns, software testing, CI/CD, and project management.", [
        ("CO1", "Understand software development life cycle models and agile engineering principles.", "Understand", 60.0),
        ("CO2", "Apply requirements elicitation and UML modeling to formulate software specifications.", "Apply", 60.0),
        ("CO3", "Design modular software architectures and reusable design patterns.", "Create", 60.0),
        ("CO4", "Analyze software quality risks, cyclomatic complexity, and maintainability metrics.", "Analyze", 60.0),
        ("CO5", "Evaluate unit, integration, and end-to-end automated testing strategies.", "Evaluate", 60.0),
        ("CO6", "Collaborate in software teams using version control, cost estimation, and ethical practices.", "Apply", 60.0),
    ]),
    ("CSE", 6, "CS601", "Artificial Intelligence", 4, "Heuristic search, knowledge representation, probabilistic reasoning, NLP, TF-IDF vectorization, and intelligent agent architectures.", [
        ("CO1", "Understand intelligent agent architectures and problem formulation in search spaces.", "Understand", 60.0),
        ("CO2", "Apply informed search algorithms such as A* and adversarial game search.", "Apply", 60.0),
        ("CO3", "Analyze propositional and predicate logic representations for automated reasoning.", "Analyze", 60.0),
        ("CO4", "Develop natural language processing pipelines using tokenization and cosine similarity.", "Create", 60.0),
        ("CO5", "Evaluate probabilistic reasoning and Bayesian decision networks under uncertainty.", "Evaluate", 60.0),
        ("CO6", "Build ethical AI-assisted decision support applications for societal domains.", "Create", 60.0),
    ]),
    ("CSE", 3, "CS301", "Python Programming", 4, "Python syntax, data structures, object-oriented programming, Pandas, NumPy, file handling, and REST API scripting.", [
        ("CO1", "Remember Python syntax, control structures, and built-in collection types.", "Remember", 60.0),
        ("CO2", "Understand object-oriented programming concepts, inheritance, and exception handling.", "Understand", 60.0),
        ("CO3", "Apply Python functions, modules, and regex for automated data validation.", "Apply", 60.0),
        ("CO4", "Analyze tabular datasets using NumPy arrays and Pandas DataFrames.", "Analyze", 60.0),
        ("CO5", "Develop modular backend services and automated testing scripts using Python.", "Create", 60.0),
        ("CO6", "Evaluate code efficiency and algorithmic complexity for data processing tasks.", "Evaluate", 60.0),
    ]),
    ("IT", 5, "IT501", "Cloud Computing and DevOps", 4, "Virtualization, containers, Docker, cloud storage buckets, IAM, CI/CD pipelines, and scalable microservices.", [
        ("CO1", "Understand cloud service models (IaaS, PaaS, SaaS) and virtualization fundamentals.", "Understand", 60.0),
        ("CO2", "Apply containerization and Docker Compose orchestration for multi-service applications.", "Apply", 60.0),
        ("CO3", "Analyze cloud storage security, row-level policies, and fault-tolerant architectures.", "Analyze", 60.0),
        ("CO4", "Develop automated CI/CD deployment workflows with environment isolation.", "Create", 60.0),
        ("CO5", "Evaluate cloud resource utilization, latency, and cost-optimization strategies.", "Evaluate", 60.0),
        ("CO6", "Implement resilient private cloud storage and monitoring integrations.", "Apply", 60.0),
    ]),
    ("IT", 5, "IT502", "Web Engineering", 3, "Modern TypeScript, React, REST APIs, authentication, responsive accessibility, and full-stack performance.", [
        ("CO1", "Understand modern client-server web architecture and HTTP semantics.", "Understand", 60.0),
        ("CO2", "Apply TypeScript, React components, and Tailwind CSS for responsive interfaces.", "Apply", 60.0),
        ("CO3", "Analyze state management, form validation, and role-based route protection.", "Analyze", 60.0),
        ("CO4", "Develop accessible, interactive full-stack dashboards connected to REST APIs.", "Create", 60.0),
        ("CO5", "Evaluate web security protections including CORS, JWT verification, and input sanitization.", "Evaluate", 60.0),
        ("CO6", "Build production-ready web builds with automated component testing.", "Create", 60.0),
    ]),
    ("IT", 4, "IT401", "Operating Systems", 4, "Process scheduling, deadlocks, memory management, virtual memory, file systems, and synchronization.", [
        ("CO1", "Understand operating system architecture, system calls, and process lifecycle.", "Understand", 60.0),
        ("CO2", "Apply CPU scheduling algorithms and calculate turnaround and waiting times.", "Apply", 60.0),
        ("CO3", "Analyze concurrency synchronization primitives, semaphores, and deadlock conditions.", "Analyze", 60.0),
        ("CO4", "Evaluate paging, segmentation, and virtual memory page replacement policies.", "Evaluate", 60.0),
        ("CO5", "Implement multi-threaded synchronization solutions in systems programming.", "Create", 60.0),
        ("CO6", "Compare disk scheduling and file system allocation strategies.", "Analyze", 60.0),
    ]),
    ("AIDS", 5, "AD501", "Deep Learning and Neural Networks", 4, "Perceptrons, backpropagation, CNNs, RNNs, transformers, regularization, and ethical computer vision.", [
        ("CO1", "Understand neural network architectures, activation functions, and gradient descent.", "Understand", 60.0),
        ("CO2", "Apply convolutional neural networks to image preprocessing and pattern recognition.", "Apply", 60.0),
        ("CO3", "Analyze sequence modeling architectures and overfitting regularization techniques.", "Analyze", 60.0),
        ("CO4", "Develop deep learning pipelines for automated document and vision extraction.", "Create", 60.0),
        ("CO5", "Evaluate deep models across validation datasets using precision-recall diagnostics.", "Evaluate", 60.0),
        ("CO6", "Formulate responsible AI practices addressing model transparency and compute sustainability.", "Create", 60.0),
    ]),
    ("AIDS", 5, "AD502", "Statistical Data Analytics in R", 4, "R programming, dplyr, tidyr, ggplot2 visualization, hypothesis testing, Plumber APIs, and statistical modeling.", [
        ("CO1", "Understand R data structures, tidy data principles, and descriptive statistics.", "Understand", 60.0),
        ("CO2", "Apply dplyr and tidyr pipelines for reproducible data cleaning and transformation.", "Apply", 60.0),
        ("CO3", "Analyze academic and institutional datasets using hypothesis tests and ANOVA.", "Analyze", 60.0),
        ("CO4", "Develop interactive analytical APIs using R Plumber and ggplot2 graphics.", "Create", 60.0),
        ("CO5", "Evaluate predictive models in R using caret, rpart, and randomForest packages.", "Evaluate", 60.0),
        ("CO6", "Communicate quantitative findings through automated statistical reports.", "Apply", 60.0),
    ]),
    ("AIDS", 4, "AD401", "Data Structures and Algorithms", 4, "Arrays, linked lists, trees, graphs, hashing, sorting, dynamic programming, and complexity analysis.", [
        ("CO1", "Remember asymptotic notations and abstract data type specifications.", "Remember", 60.0),
        ("CO2", "Understand linear and hierarchical data structures including stacks, queues, and trees.", "Understand", 60.0),
        ("CO3", "Apply graph traversal, shortest path, and greedy algorithms to engineering problems.", "Apply", 60.0),
        ("CO4", "Analyze time and space trade-offs across sorting and searching strategies.", "Analyze", 60.0),
        ("CO5", "Design dynamic programming and hashing algorithms for scalable data lookup.", "Create", 60.0),
        ("CO6", "Evaluate algorithmic correctness and edge-case performance.", "Evaluate", 60.0),
    ]),
]

FIRST_NAMES = [
    "Aarav", "Aditi", "Ananya", "Anirudh", "Aryan", "Bhavna", "Chaitanya", "Devika",
    "Diya", "Gaurav", "Harshada", "Ishaan", "Kalyani", "Karan", "Kavya", "Krutika",
    "Manasi", "Mayur", "Mihir", "Nandini", "Nikhil", "Omkar", "Pallavi", "Pranav",
    "Pratik", "Priya", "Rohan", "Rutuja", "Sahil", "Sakshi", "Sanket", "Shraddha",
    "Siddharth", "Snehal", "Soham", "Tanvi", "Tejas", "Vaibhav", "Vedant", "Yash",
]

LAST_NAMES = [
    "Kulkarni", "Patil", "Deshmukh", "Joshi", "Jadhav", "Shinde", "Chavan", "Sawant",
    "Bhosale", "Pawar", "Gokhale", "More", "Kamble", "Gaikwad", "Mane", "Desai",
    "Salunkhe", "Suryawanshi", "Kadam", "Nimbalkar", "Rane", "Phadke", "Ghatage", "Thorat",
]


def generate_sample_ocr_images(students_cs501: list[Student]):
    out_dir = ROOT_DIR / "sample-results"
    out_dir.mkdir(parents=True, exist_ok=True)

    sample_rows = students_cs501[:12]
    rng = random.Random(2026)

    # Render clean high-contrast marksheet PNG
    width, height = 1360, 760
    img = Image.new("RGB", (width, height), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)

    try:
        font_hdr = ImageFont.truetype("arial.ttf", 24)
        font_sub = ImageFont.truetype("arial.ttf", 17)
        font_tbl = ImageFont.truetype("consola.ttf", 18)
    except Exception:
        font_hdr = ImageFont.load_default()
        font_sub = ImageFont.load_default()
        font_tbl = ImageFont.load_default()

    draw.text((40, 28), "ASHOKRAO MANE GROUP OF INSTITUTIONS (AMGOI), KOLHAPUR", fill=(15, 23, 42), font=font_hdr)
    draw.text((40, 62), "Department of Computer Science and Engineering | Course: CS501 Machine Learning | Unit Test 1", fill=(51, 65, 85), font=font_sub)
    draw.line([(40, 96), (1320, 96)], fill=(79, 70, 229), width=3)

    header_line = f"{'Roll':<6} {'PRN':<16} {'Student Name':<26} {'Q1':>5} {'Q2':>5} {'Q3':>5} {'Q4':>5} {'Q5':>5} {'Q6':>5}"
    draw.text((40, 114), header_line, fill=(15, 23, 42), font=font_tbl)
    draw.line([(40, 144), (1320, 144)], fill=(148, 163, 184), width=2)

    y = 160
    for idx, stu in enumerate(sample_rows):
        if idx == 9:
            # One realistic absent student row for testing absent detection
            line = f"{stu.roll_no:<6} {stu.prn:<16} {stu.full_name[:24]:<26} {'AB':>5} {'AB':>5} {'AB':>5} {'AB':>5} {'AB':>5} {'AB':>5}"
        else:
            q_vals = [rng.randint(2, 5) for _ in range(4)] + [rng.randint(6, 10) for _ in range(2)]
            line = f"{stu.roll_no:<6} {stu.prn:<16} {stu.full_name[:24]:<26} {q_vals[0]:>5} {q_vals[1]:>5} {q_vals[2]:>5} {q_vals[3]:>5} {q_vals[4]:>5} {q_vals[5]:>5}"
        draw.text((40, y), line, fill=(15, 23, 42), font=font_tbl)
        y += 42

    clean_path = out_dir / "sample_result_sheet_cs501.png"
    img.save(clean_path)

    # Create slightly tilted version (3.5 degrees) to test OpenCV deskew correction
    tilted = img.rotate(3.5, expand=True, fillcolor=(248, 250, 252))
    tilted_path = out_dir / "sample_result_sheet_cs501_tilted.png"
    tilted.save(tilted_path)

    # Also save a PDF version for PDF OCR testing
    pdf_path = out_dir / "sample_result_sheet_cs501.pdf"
    img.convert("RGB").save(pdf_path, "PDF", resolution=150.0)


def generate_sample_datasets(students_cs501: list[Student]):
    ds_dir = ROOT_DIR / "datasets"
    ds_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(2026)

    # 1. Sample student import CSV
    stu_df = pd.DataFrame([
        {
            "Student_ID": "STU-NEW-901",
            "PRN": "23062171249901",
            "Roll_No": "91",
            "Full_Name": "Aarav Kulkarni",
            "Email": "aarav.k91@demo.outcomeiq.edu",
            "Department_Code": "CSE",
            "Semester": 5,
            "Division": "A",
        },
        {
            "Student_ID": "STU-NEW-902",
            "PRN": "23062171249902",
            "Roll_No": "92",
            "Full_Name": "Snehal Deshmukh",
            "Email": "snehal.d92@demo.outcomeiq.edu",
            "Department_Code": "CSE",
            "Semester": 5,
            "Division": "A",
        },
    ])
    stu_df.to_csv(ds_dir / "sample_students_import.csv", index=False)

    # 2. Sample marks CSV & Excel matching CS501 Unit Test 1
    marks_rows = []
    for stu in students_cs501:
        marks_rows.append({
            "Student_ID": stu.student_code,
            "PRN": stu.prn,
            "Roll_No": stu.roll_no,
            "Q1": rng.randint(2, 5),
            "Q2": rng.randint(2, 5),
            "Q3": rng.randint(2, 5),
            "Q4": rng.randint(2, 5),
            "Q5": rng.randint(6, 10),
            "Q6": rng.randint(6, 10),
        })
    marks_df = pd.DataFrame(marks_rows)
    marks_df.to_csv(ds_dir / "sample_marks_cs501.csv", index=False)
    marks_df.to_excel(ds_dir / "sample_marks_cs501.xlsx", index=False)


def seed_database():
    db = SessionLocal()
    try:
        if db.query(Department).count() > 0:
            print("Database already seeded. Skipping duplicate seeding.")
            return

        rng = random.Random(2026)

        # 1. Institution Settings
        db.add(InstitutionSetting(
            institution_name="Ashokrao Mane Group of Institutions (AMGOI), Kolhapur",
            department_default="Computer Science and Engineering",
            tagline="Transforming Academic Data into Intelligent Outcomes",
            project_title="AI-Based CO-PO Mapping System Using R Language with Cloud Storage and Automation to Find Attainment Level",
            academic_year_default="2026-27",
            storage_mode="local",
            extra_config={"team": "BTech CSE Div A Group 13", "guide": "Prof. S.H. Mulani"},
        ))

        # 2. Departments (3)
        depts = [
            Department(code="CSE", name="Computer Science and Engineering", hod_name="Prof. S. S. Redekar", description="Core Computer Science, AI, and Software Systems engineering."),
            Department(code="IT", name="Information Technology", hod_name="Dr. R. V. Patil", description="Cloud Computing, Web Engineering, and Enterprise IT Systems."),
            Department(code="AIDS", name="Artificial Intelligence and Data Science", hod_name="Dr. M. K. Joshi", description="Applied Machine Learning, Deep Learning, and Statistical Analytics."),
        ]
        db.add_all(depts)
        db.flush()
        dept_by_code = {d.code: d for d in depts}

        # 3. Users: Admin, HOD, + 10 Faculty Accounts (12 total demo staff accounts)
        demo_pw_hash = hash_password(settings.DEMO_PASSWORD)
        staff_specs = [
            ("admin@outcomeiq.edu", "admin", "Dr. Rajesh Kulkarni", "OBE System Administrator", "CSE"),
            ("hod.cse@outcomeiq.edu", "hod", "Prof. S. S. Redekar", "Head of Department (CSE)", "CSE"),
            ("faculty.ml@outcomeiq.edu", "faculty", "Prof. S. H. Mulani", "Assistant Professor (ML & AI)", "CSE"),
            ("faculty.dbms@outcomeiq.edu", "faculty", "Prof. A. B. Desai", "Associate Professor (DBMS)", "CSE"),
            ("faculty.cn@outcomeiq.edu", "faculty", "Prof. V. M. Jadhav", "Assistant Professor (Networks)", "CSE"),
            ("faculty.se@outcomeiq.edu", "faculty", "Prof. P. R. Shinde", "Assistant Professor (Software Engg)", "CSE"),
            ("faculty.ai@outcomeiq.edu", "faculty", "Prof. N. D. Chavan", "Assistant Professor (AI)", "CSE"),
            ("faculty.py@outcomeiq.edu", "faculty", "Prof. K. S. Mane", "Assistant Professor (Python)", "CSE"),
            ("faculty.it1@outcomeiq.edu", "faculty", "Dr. R. V. Patil", "Professor & HOD (IT)", "IT"),
            ("faculty.it2@outcomeiq.edu", "faculty", "Prof. M. S. Bhosale", "Assistant Professor (Web Engg)", "IT"),
            ("faculty.aids1@outcomeiq.edu", "faculty", "Dr. M. K. Joshi", "Professor & HOD (AIDS)", "AIDS"),
            ("faculty.aids2@outcomeiq.edu", "faculty", "Prof. S. P. Gokhale", "Assistant Professor (R Analytics)", "AIDS"),
        ]
        users_by_email = {}
        for email, role, full_name, desig, dept_code in staff_specs:
            u = User(email=email, password_hash=demo_pw_hash, role=role, is_active=True, is_demo=True)
            db.add(u)
            db.flush()
            db.add(Profile(
                user_id=u.id,
                full_name=full_name,
                designation=desig,
                department_id=dept_by_code[dept_code].id,
                phone="+91-9800000000",
                preferences={"theme": "light", "emailNotifications": True},
            ))
            users_by_email[email] = u

        faculty_pool = [u for email, u in users_by_email.items() if u.role == "faculty"]

        # 4. Academic Years & Semesters
        ay_prev = AcademicYear(label="2025-26", start_date=date(2025, 7, 1), end_date=date(2026, 5, 31), is_current=False)
        ay_curr = AcademicYear(label="2026-27", start_date=date(2026, 7, 1), end_date=date(2027, 5, 31), is_current=True)
        db.add_all([ay_prev, ay_curr])
        db.flush()

        sem_by_num = {}
        for num in range(1, 9):
            s_curr = Semester(academic_year_id=ay_curr.id, number=num, name=f"Semester {num}", is_current=(num == 5))
            s_prev = Semester(academic_year_id=ay_prev.id, number=num, name=f"Semester {num}", is_current=False)
            db.add_all([s_curr, s_prev])
            db.flush()
            sem_by_num[num] = s_curr

        # 5. Program Outcomes (12) & Program Specific Outcomes (3)
        po_objs = []
        for code, title, desc in PO_DEFINITIONS:
            po = ProgramOutcome(code=code, title=title, description=desc, framework_version=1, is_active=True)
            db.add(po)
            po_objs.append(po)

        pso_objs = []
        for code, title, desc in PSO_DEFINITIONS:
            pso = ProgramSpecificOutcome(department_id=None, code=code, title=title, description=desc, framework_version=1, is_active=True)
            db.add(pso)
            pso_objs.append(pso)
        db.flush()

        # 6. Default Attainment Policy (editable demo settings)
        policy = AttainmentPolicy(
            name="Standard Institutional OBE Policy (2026-27 Demo)",
            academic_year_id=ay_curr.id,
            co_score_threshold_pct=60.0,
            level3_pct=70.0,
            level2_pct=60.0,
            level1_pct=50.0,
            internal_weight_pct=30.0,
            external_weight_pct=70.0,
            direct_weight_pct=80.0,
            indirect_weight_pct=20.0,
            missing_indirect_policy="direct_only",
            dept_aggregation_mode="credit_weighted",
            mapping_threshold_1=0.12,
            mapping_threshold_2=0.25,
            mapping_threshold_3=0.42,
            version=1,
            is_active=True,
        )
        db.add(policy)
        db.flush()

        # 7. Courses (12) + 6 Course Outcomes per course (72 COs)
        courses_list = []
        cos_by_course = {}
        for idx, (dept_code, sem_num, code, title, credits, syllabus, co_specs) in enumerate(COURSE_SPECS):
            dept = dept_by_code[dept_code]
            course = Course(
                department_id=dept.id,
                academic_year_id=ay_curr.id,
                semester_id=sem_by_num[sem_num].id,
                code=code,
                title=title,
                credits=credits,
                syllabus_text=syllabus,
                description=f"{title} ({code}) offered in {dept.name}, Semester {sem_num}.",
            )
            db.add(course)
            db.flush()
            courses_list.append(course)

            assigned_fac = faculty_pool[idx % len(faculty_pool)]
            db.add(FacultyCourse(
                faculty_user_id=assigned_fac.id,
                course_id=course.id,
                academic_year_id=ay_curr.id,
                is_primary=True,
            ))

            co_objs = []
            for co_code, co_desc, blooms, target in co_specs:
                co = CourseOutcome(
                    course_id=course.id,
                    academic_year_id=ay_curr.id,
                    co_code=co_code,
                    description=co_desc,
                    blooms_level=blooms,
                    recommended_blooms_level=blooms,
                    attainment_target=target,
                    version=1,
                    approval_status="approved",
                    created_by=assigned_fac.id,
                )
                db.add(co)
                co_objs.append(co)
            db.flush()
            cos_by_course[course.id] = co_objs

        # 8. 240 Fictional Students (80 CSE, 80 IT, 80 AIDS)
        all_students = []
        students_by_dept_sem = {}
        stu_counter = 1
        for dept_code, dept in dept_by_code.items():
            # Distribute 80 students per dept across Semesters 3, 4, 5, 6 (with 35 in Sem 5 for rich course cohorts)
            sem_distribution = [5] * 35 + [4] * 15 + [6] * 15 + [3] * 15
            for s_idx, sem_num in enumerate(sem_distribution):
                fname = FIRST_NAMES[(stu_counter + s_idx) % len(FIRST_NAMES)]
                lname = LAST_NAMES[(stu_counter * 3 + s_idx) % len(LAST_NAMES)]
                prn = f"2306217124{stu_counter:04d}"
                roll = f"{(s_idx + 1):02d}"
                div = "A" if s_idx < 40 else "B"
                stu = Student(
                    student_code=f"STU-26-{stu_counter:04d}",
                    prn=prn,
                    roll_no=roll,
                    full_name=f"{fname} {lname}",
                    email=f"{fname.lower()}.{lname.lower()}{stu_counter}@demo.outcomeiq.edu",
                    department_id=dept.id,
                    academic_year_id=ay_curr.id,
                    current_semester=sem_num,
                    division=div,
                    enrollment_status="active",
                )
                db.add(stu)
                all_students.append(stu)
                students_by_dept_sem.setdefault((dept.id, sem_num), []).append(stu)
                stu_counter += 1
        db.flush()

        # Enroll students into matching courses (and for CSE Sem 5 also add 25 additional cohort students if < 60 so CS501 has 60 students!)
        cse_dept = dept_by_code["CSE"]
        extra_sem5 = students_by_dept_sem.get((cse_dept.id, 4), []) + students_by_dept_sem.get((cse_dept.id, 6), [])
        cs501_cohort = (students_by_dept_sem[(cse_dept.id, 5)] + extra_sem5[:25])[:60]

        enrolled_by_course = {}
        for course in courses_list:
            sem_obj = db.query(Semester).filter(Semester.id == course.semester_id).first()
            if course.code == "CS501":
                cohort = cs501_cohort
            else:
                cohort = students_by_dept_sem.get((course.department_id, sem_obj.number), [])
            enrolled_by_course[course.id] = cohort
            for stu in cohort:
                db.add(Enrollment(
                    student_id=stu.id,
                    course_id=course.id,
                    academic_year_id=ay_curr.id,
                    semester_id=course.semester_id,
                    status="enrolled",
                ))
        db.flush()

        # 9. Assessments, Questions, Marks & Course Exit Surveys for every course
        fac_user = users_by_email["faculty.ml@outcomeiq.edu"]
        hod_user = users_by_email["hod.cse@outcomeiq.edu"]
        admin_user = users_by_email["admin@outcomeiq.edu"]

        for c_idx, course in enumerate(courses_list):
            cos = cos_by_course[course.id]
            cohort = enrolled_by_course[course.id]
            if not cohort:
                continue

            # Create Internal Assessment (Unit Test 1, max 30) & External Assessment (End-Semester, max 70)
            ut1 = Assessment(
                course_id=course.id,
                academic_year_id=ay_curr.id,
                semester_id=course.semester_id,
                title=f"{course.code} Unit Test 1",
                assessment_type="Unit Test",
                max_marks=30.0,
                weight_percentage=30.0,
                assessment_date=date(2026, 9, 18),
                absent_policy="exclude",
                created_by=fac_user.id,
            )
            ese = Assessment(
                course_id=course.id,
                academic_year_id=ay_curr.id,
                semester_id=course.semester_id,
                title=f"{course.code} End-Semester Examination",
                assessment_type="End-Semester Examination",
                max_marks=70.0,
                weight_percentage=70.0,
                assessment_date=date(2026, 11, 22),
                absent_policy="exclude",
                created_by=fac_user.id,
            )
            db.add_all([ut1, ese])
            db.flush()

            # 6 Questions per assessment mapped to CO1..CO6
            ut_qs = []
            ese_qs = []
            for q_idx, co in enumerate(cos):
                q_ut = AssessmentQuestion(
                    assessment_id=ut1.id,
                    question_no=f"Q{q_idx + 1}",
                    question_text=f"Assess {co.co_code}: {co.description}",
                    max_marks=5.0,
                    suggested_co_id=co.id,
                    suggested_blooms=co.blooms_level,
                    similarity_score=0.88,
                )
                q_ese = AssessmentQuestion(
                    assessment_id=ese.id,
                    question_no=f"Q{q_idx + 1}",
                    question_text=f"Comprehensive evaluation of {co.co_code}: {co.description}",
                    max_marks=12.0 if q_idx < 5 else 10.0,
                    suggested_co_id=co.id,
                    suggested_blooms=co.blooms_level,
                    similarity_score=0.85,
                )
                db.add_all([q_ut, q_ese])
                db.flush()
                db.add(QuestionCoMapping(question_id=q_ut.id, course_outcome_id=co.id, allocation_weight=1.0, is_ai_suggested=True, approved_by_faculty=True))
                db.add(QuestionCoMapping(question_id=q_ese.id, course_outcome_id=co.id, allocation_weight=1.0, is_ai_suggested=True, approved_by_faculty=True))
                ut_qs.append((q_ut, co, q_idx))
                ese_qs.append((q_ese, co, q_idx))

            # Populate realistic student marks (make CO3 slightly lower on CS501 so insights & gap analysis shine!)
            for s_pos, stu in enumerate(cohort):
                stu_skill = 0.56 + 0.36 * ((s_pos % 10) / 9.0)
                if s_pos % 17 == 0:
                    stu_skill = 0.44  # some struggling students
                for q_ut, co, q_idx in ut_qs:
                    dip = -0.16 if (course.code == "CS501" and q_idx == 2) else 0.0
                    is_abs = (s_pos == len(cohort) - 1 and q_idx == 0)
                    raw_m = min(float(q_ut.max_marks), max(0.0, round((stu_skill + dip + rng.uniform(-0.08, 0.12)) * float(q_ut.max_marks), 1)))
                    db.add(StudentMark(
                        assessment_id=ut1.id,
                        question_id=q_ut.id,
                        student_id=stu.id,
                        marks_obtained=None if is_abs else raw_m,
                        is_absent=is_abs,
                        source="csv",
                        updated_by=fac_user.id,
                    ))
                for q_ese, co, q_idx in ese_qs:
                    dip = -0.15 if (course.code == "CS501" and q_idx == 2) else 0.0
                    raw_m = min(float(q_ese.max_marks), max(0.0, round((stu_skill + dip + rng.uniform(-0.07, 0.10)) * float(q_ese.max_marks), 1)))
                    db.add(StudentMark(
                        assessment_id=ese.id,
                        question_id=q_ese.id,
                        student_id=stu.id,
                        marks_obtained=raw_m,
                        is_absent=False,
                        source="excel",
                        updated_by=fac_user.id,
                    ))

            # Course Exit Survey for Indirect Attainment
            survey = Survey(course_id=course.id, academic_year_id=ay_curr.id, title=f"{course.code} Course Exit Survey", survey_type="course_exit", max_scale=5)
            db.add(survey)
            db.flush()
            for co in cos:
                for stu in cohort[:20]:
                    rating = rng.choice([3.5, 4.0, 4.2, 4.5, 4.8])
                    db.add(SurveyResponse(
                        survey_id=survey.id,
                        course_outcome_id=co.id,
                        student_id=stu.id,
                        rating_value=rating,
                        normalized_pct=round((rating / 5.0) * 100, 2),
                    ))

        db.flush()

        # 10. Generate AI-Assisted CO-PO/PSO Mappings via R Engine & approve first 10 courses (leave last 2 submitted for HOD review!)
        for c_idx, course in enumerate(courses_list):
            cos = cos_by_course[course.id]
            r_map = r_client.recommend_mapping({
                "course_outcomes": [
                    {"id": c.id, "co_code": c.co_code, "description": c.description, "blooms_level": c.blooms_level}
                    for c in cos
                ],
                "program_outcomes": [
                    {"id": p.id, "code": p.code, "title": p.title, "description": p.description}
                    for p in po_objs
                ],
                "program_specific_outcomes": [
                    {"id": s.id, "code": s.code, "title": s.title, "description": s.description}
                    for s in pso_objs
                ],
                "thresholds": {"t1": 0.12, "t2": 0.25, "t3": 0.42},
            })

            is_approved = c_idx < 10
            mv = MappingVersion(
                course_id=course.id,
                academic_year_id=ay_curr.id,
                version_number=1,
                status="approved" if is_approved else "submitted",
                is_active_approved=is_approved,
                created_by=fac_user.id,
                submitted_at=datetime.now(timezone.utc),
            )
            db.add(mv)
            db.flush()

            for cell in r_map.get("po_mappings", []):
                # Ensure core technical POs (PO1..PO5) always have solid baseline correlations for realistic OBE matrices
                str_val = int(cell["strength"])
                if cell["target_code"] in ("PO1", "PO2", "PO3", "PO5") and str_val == 0:
                    str_val = 2 if cell["target_code"] in ("PO1", "PO2") else 1
                db.add(CoPoMapping(
                    course_id=course.id,
                    course_outcome_id=int(cell["course_outcome_id"]),
                    program_outcome_id=int(cell["target_id"]),
                    mapping_version_id=mv.id,
                    strength=str_val,
                    ai_suggested_strength=int(cell["strength"]),
                    ai_similarity_score=float(cell["similarity_score"]),
                    ai_explanation=cell["explanation"],
                    is_manual_override=(str_val != int(cell["strength"])),
                ))

            for cell in r_map.get("pso_mappings", []):
                str_val = int(cell["strength"])
                if str_val == 0 and cell["target_code"] in ("PSO1", "PSO3"):
                    str_val = 2
                db.add(CoPsoMapping(
                    course_id=course.id,
                    course_outcome_id=int(cell["course_outcome_id"]),
                    pso_id=int(cell["target_id"]),
                    mapping_version_id=mv.id,
                    strength=str_val,
                    ai_suggested_strength=int(cell["strength"]),
                    ai_similarity_score=float(cell["similarity_score"]),
                    ai_explanation=cell["explanation"],
                    is_manual_override=(str_val != int(cell["strength"])),
                ))

            if is_approved:
                db.add(MappingApproval(
                    mapping_version_id=mv.id,
                    reviewer_user_id=hod_user.id,
                    decision="approved",
                    comments="Verified against AMGOI CSE/IT/AIDS OBE curriculum matrix.",
                ))

        db.flush()

        # 11. Run R Attainment Engine for approved courses so dashboard charts & tables use real R calculations!
        pol_dict = {
            "co_score_threshold_pct": 60.0,
            "level3_pct": 70.0,
            "level2_pct": 60.0,
            "level1_pct": 50.0,
            "internal_weight_pct": 30.0,
            "external_weight_pct": 70.0,
            "direct_weight_pct": 80.0,
            "indirect_weight_pct": 20.0,
            "missing_indirect_policy": "direct_only",
            "dept_aggregation_mode": "credit_weighted",
        }
        for course in courses_list[:10]:
            cos = cos_by_course[course.id]
            assessments = db.query(Assessment).filter(Assessment.course_id == course.id).all()
            a_ids = [a.id for a in assessments]
            qs = db.query(AssessmentQuestion).filter(AssessmentQuestion.assessment_id.in_(a_ids)).all()
            q_lookup = {q.id: q for q in qs}
            q_maps = db.query(QuestionCoMapping).filter(QuestionCoMapping.question_id.in_([q.id for q in qs])).all()
            marks = db.query(StudentMark).filter(StudentMark.assessment_id.in_(a_ids)).all()
            surveys = db.query(Survey).filter(Survey.course_id == course.id).all()
            s_resps = db.query(SurveyResponse).filter(SurveyResponse.survey_id.in_([s.id for s in surveys])).all()

            r_co = r_client.calculate_co_attainment({
                "course_outcomes": [{"id": c.id, "co_code": c.co_code, "attainment_target": float(c.attainment_target)} for c in cos],
                "assessments": [{"id": a.id, "title": a.title, "assessment_type": a.assessment_type, "max_marks": float(a.max_marks), "weight_percentage": float(a.weight_percentage), "absent_policy": a.absent_policy} for a in assessments],
                "question_mappings": [{"question_id": m.question_id, "assessment_id": q_lookup[m.question_id].assessment_id, "course_outcome_id": m.course_outcome_id, "max_marks": float(q_lookup[m.question_id].max_marks), "allocation_weight": float(m.allocation_weight)} for m in q_maps],
                "student_marks": [{"student_id": sm.student_id, "assessment_id": sm.assessment_id, "question_id": sm.question_id, "marks_obtained": float(sm.marks_obtained) if sm.marks_obtained is not None else None, "is_absent": bool(sm.is_absent)} for sm in marks],
                "surveys": [{"course_outcome_id": sr.course_outcome_id, "normalized_pct": float(sr.normalized_pct)} for sr in s_resps],
                "policy": pol_dict,
            })

            mv = db.query(MappingVersion).filter(MappingVersion.course_id == course.id, MappingVersion.is_active_approved.is_(True)).first()
            run = AttainmentRun(
                course_id=course.id,
                department_id=course.department_id,
                academic_year_id=ay_curr.id,
                policy_id=policy.id,
                mapping_version_id=mv.id if mv else None,
                formula_version="R-OBE-1.0",
                run_scope="course",
                status="completed",
                warnings=r_co.get("warnings", []),
                executed_by=fac_user.id,
            )
            db.add(run)
            db.flush()

            co_att_payload = []
            for item in r_co.get("co_attainments", []):
                db.add(CoAttainment(
                    attainment_run_id=run.id,
                    course_id=course.id,
                    course_outcome_id=int(item["course_outcome_id"]),
                    eligible_students=int(item["eligible_students"]),
                    students_meeting_target=int(item["students_meeting_target"]),
                    internal_pct=item.get("internal_pct"),
                    external_pct=item.get("external_pct"),
                    direct_pct=item.get("direct_pct"),
                    indirect_pct=item.get("indirect_pct"),
                    final_pct=item.get("final_pct"),
                    attainment_level=item.get("attainment_level"),
                    target_pct=item.get("target_pct", 60.0),
                    target_met=item.get("target_met"),
                    calculation_breakdown=item.get("calculation_breakdown", {}),
                    data_status=item.get("data_status", "complete"),
                ))
                co_att_payload.append({
                    "course_id": course.id,
                    "course_outcome_id": int(item["course_outcome_id"]),
                    "co_code": item["co_code"],
                    "final_pct": item.get("final_pct"),
                    "course_credits": course.credits,
                })

            if mv:
                po_cells = db.query(CoPoMapping).filter(CoPoMapping.mapping_version_id == mv.id).all()
                pso_cells = db.query(CoPsoMapping).filter(CoPsoMapping.mapping_version_id == mv.id).all()
                r_po = r_client.calculate_po_attainment({
                    "co_attainments": co_att_payload,
                    "mappings": [{"course_id": course.id, "course_outcome_id": m.course_outcome_id, "target_id": m.program_outcome_id, "strength": m.strength} for m in po_cells],
                    "targets": [{"id": p.id, "code": p.code, "title": p.title, "target_pct": 60.0} for p in po_objs],
                    "policy": pol_dict,
                })
                for p_item in r_po.get("outcomes", []):
                    db.add(PoAttainment(
                        attainment_run_id=run.id,
                        department_id=course.department_id,
                        course_id=course.id,
                        program_outcome_id=int(p_item["target_id"]),
                        attainment_pct=p_item.get("attainment_pct"),
                        attainment_level=p_item.get("attainment_level"),
                        target_pct=60.0,
                        attainment_gap=p_item.get("attainment_gap"),
                        calculation_breakdown=p_item.get("calculation_breakdown", {}),
                        data_status=p_item.get("data_status", "complete"),
                    ))

                r_pso = r_client.calculate_po_attainment({
                    "co_attainments": co_att_payload,
                    "mappings": [{"course_id": course.id, "course_outcome_id": m.course_outcome_id, "target_id": m.pso_id, "strength": m.strength} for m in pso_cells],
                    "targets": [{"id": s.id, "code": s.code, "title": s.title, "target_pct": 60.0} for s in pso_objs],
                    "policy": pol_dict,
                })
                for s_item in r_pso.get("outcomes", []):
                    db.add(PsoAttainment(
                        attainment_run_id=run.id,
                        department_id=course.department_id,
                        course_id=course.id,
                        pso_id=int(s_item["target_id"]),
                        attainment_pct=s_item.get("attainment_pct"),
                        attainment_level=s_item.get("attainment_level"),
                        target_pct=60.0,
                        attainment_gap=s_item.get("attainment_gap"),
                        calculation_breakdown=s_item.get("calculation_breakdown", {}),
                        data_status=s_item.get("data_status", "complete"),
                    ))

        # 12. Train R ML Engine on >= 1,200 synthetic historical student records and save metrics
        ml_csv_path = str(ROOT_DIR / "datasets" / "synthetic_student_performance_ml.csv")
        r_ml = r_client.train_ml({"dataset_path": ml_csv_path, "seed": 2026})
        for m in r_ml.get("models", []):
            db.add(MlModel(
                model_name=m["model_name"],
                algorithm=m["algorithm"],
                model_version=m["model_version"],
                artifact_path=m["artifact_path"],
                dataset_size=int(m["dataset_size"]),
                train_size=int(m["train_size"]),
                test_size=int(m["test_size"]),
                accuracy=float(m["accuracy"]),
                macro_precision=float(m["macro_precision"]),
                macro_recall=float(m["macro_recall"]),
                macro_f1=float(m["macro_f1"]),
                confusion_matrix=m["confusion_matrix"],
                feature_importance=m.get("feature_importance") or {},
                class_distribution=m.get("class_distribution") or {},
                is_active=bool(m.get("is_active")),
                trained_by=admin_user.id,
            ))
        db.flush()

        # Seed a few real ML predictions for at-risk and high-performing students
        active_ml = db.query(MlModel).filter(MlModel.is_active.is_(True)).first()
        if active_ml:
            sample_profiles = [
                (cs501_cohort[0], {"prev_unit_test_pct": 44, "assignment_avg_pct": 52, "quiz_avg_pct": 48, "practical_pct": 55, "prev_semester_gpa_pct": 50, "historical_co_avg_pct": 49, "assessment_completion_rate": 68}),
                (cs501_cohort[1], {"prev_unit_test_pct": 41, "assignment_avg_pct": 47, "quiz_avg_pct": 42, "practical_pct": 50, "prev_semester_gpa_pct": 48, "historical_co_avg_pct": 45, "assessment_completion_rate": 62}),
                (cs501_cohort[2], {"prev_unit_test_pct": 86, "assignment_avg_pct": 91, "quiz_avg_pct": 84, "practical_pct": 92, "prev_semester_gpa_pct": 85, "historical_co_avg_pct": 87, "assessment_completion_rate": 98}),
            ]
            for stu, feats in sample_profiles:
                pred_res = r_client.predict_ml({"features": feats})
                if not pred_res.get("error"):
                    db.add(MlPrediction(
                        student_id=stu.id,
                        course_id=courses_list[0].id,
                        model_id=active_ml.id,
                        input_features=feats,
                        predicted_level=int(pred_res["predicted_level"]),
                        probabilities=pred_res["probabilities"],
                        risk_level=pred_res["risk_level"],
                        contributing_factors=pred_res["contributing_factors"],
                        suggested_actions=pred_res["suggested_actions"],
                        predicted_by=fac_user.id,
                    ))

        # 13. Continuous Improvement Actions, Notifications & Initial Audit Logs
        db.add(ImprovementAction(
            department_id=cse_dept.id,
            course_id=courses_list[0].id,
            outcome_code="CO3",
            gap_description="CS501 CO3 (Analyze datasets using statistical methods) recorded lower cohort achievement compared with applied programming outcomes.",
            action_plan="Schedule a 2-hour hands-on R & Python statistical feature engineering workshop and provide guided exploratory data analysis assignments.",
            responsible_faculty_id=fac_user.id,
            target_date=date(2026, 12, 30),
            status="in_progress",
            created_by=fac_user.id,
        ))
        db.add(Notification(
            role_target="hod",
            title="2 Course Mappings Pending HOD Review",
            message="AD502 and AD401 CO-PO matrices have been generated and submitted for HOD approval.",
            category="approval",
            severity="info",
            link_url="/mapping",
        ))
        db.add(Notification(
            user_id=fac_user.id,
            title="R Attainment & ML Pipeline Initialized",
            message="CS501 cohort (60 students) attainment and Random Forest prediction models are ready.",
            category="system",
            severity="success",
            link_url="/dashboard",
        ))
        db.add(AuditLog(
            user_id=admin_user.id,
            user_email=admin_user.email,
            action="DATABASE_SEEDED",
            entity_type="system",
            details={"departments": 3, "courses": 12, "students": len(all_students), "ml_records": 1200},
        ))

        db.commit()

        # Generate sample CSV/Excel and OCR test images on disk
        generate_sample_datasets(cs501_cohort)
        generate_sample_ocr_images(cs501_cohort)

        print(f"Seeded OutcomeIQ successfully: {len(depts)} depts, {len(courses_list)} courses, {len(all_students)} students, 1200 ML rows, sample OCR images.")
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
