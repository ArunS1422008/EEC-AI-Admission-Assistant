import json, random, hashlib
from collections import Counter

OUT = '/content/drive/MyDrive/EEC_Fine_Tuning'
R = random.Random(20270007)
recs = [json.loads(l) for l in open(f'{OUT}/eec_5000_students.jsonl', encoding='utf-8')]
SYSTEM = ("You are the AI admission assistant of SRM Easwari Engineering College, Ramapuram, Chennai. "
          "Answer only from verified institutional information and the applicant data provided. If a detail (fees, dates, "
          "scholarship amounts, seat availability, PG programmes) is not available, say so clearly and refer the user to the "
          "admission office. Never invent facts and never reveal OTPs, passwords or other applicants' data.")
NA = "Details not available in supplied institutional source."
MIN = {'General': 45}
minreq = lambda c: 45 if c == 'General' else 40
DEPTS = ["Information Technology", "Biomedical Engineering", "Automobile Engineering", "Artificial Intelligence and Data Science",
         "Computer Science and Engineering", "Robotics and Automation", "Civil Engineering", "Mechanical Engineering",
         "Electrical and Electronics Engineering", "Electronics and Communication Engineering",
         "Computer Science and Engineering – Artificial Intelligence and Machine Learning",
         "Computer Science and Engineering – Cyber Security", "Computer Science and Business Systems",
         "Computer Science and Design", "Biotechnology"]
CATS = ['Admission Procedure', 'Eligibility', 'Programs Offered', 'Scholarship', 'Hostel', 'Application Status', 'Documents',
        'International Admission', 'Fees', 'Department Information']
INTRO = ["Thank you for contacting SRM Easwari Engineering College admissions.", "Thank you for your enquiry.",
         "Hello, thanks for reaching out to the admissions team.", "Thanks for your question."]
CLOSE = ["Please contact the admission office if you need further help.", "The admission office will be happy to assist further.", ""]

def pick(l): return R.choice(l)
def pending_docs(r):
    return [(d['document_name'], d['document_verification_status'], d['document_missing_reason']) for d in r['document_information']['document_records']
            if d['document_required'] and d['document_verification_status'] in ('Pending', 'Rejected')]
def req_docs(r): return [d for d in r['document_information']['document_records'] if d['document_required']]
def doc_ctx(r):
    return '; '.join(f"{d['document_name']}: {d['document_verification_status']}" + (f" ({d['document_missing_reason']})" if d['document_missing_reason'] else '') for d in req_docs(r))
def prog(r): return r['admission_information']['program_type']
def dept(r):
    d = r['course_information']['preferred_department']
    return 'programme to be confirmed (PG programme list pending confirmation)' if d.startswith('UNVERIFIED') else d
def coh(r): return r['admission_information']['primary_admission_category']

# ---------------------------------------------------------------- response builders
def doc_response(r):
    req = req_docs(r); pend = [d for d in req if d['document_verification_status'] == 'Pending']
    rej = [d for d in req if d['document_verification_status'] == 'Rejected']
    upl = [d for d in req if d['document_verification_status'] == 'Uploaded']; ver = [d for d in req if d['document_verification_status'] == 'Verified']
    parts = [pick(INTRO)]
    if not req: return parts[0] + " No required documents are currently listed for your application. " + pick(CLOSE)
    if rej:
        parts.append("The following documents were rejected and need to be re-uploaded: " + '; '.join(f"{d['document_name']} ({d['document_missing_reason']})" for d in rej) + ". Please upload a clear, complete scanned copy.")
    if pend:
        parts.append("These documents are still pending: " + '; '.join(f"{d['document_name']} ({d['document_missing_reason']})" for d in pend) + ".")
    if upl: parts.append(f"{len(upl)} document(s) are uploaded and awaiting verification: " + ', '.join(d['document_name'] for d in upl) + ".")
    if ver: parts.append(f"{len(ver)} document(s) are already verified.")
    if not rej and not pend: parts.append("All your required documents are uploaded; the admission office will complete verification of the remaining ones.")
    return ' '.join(parts + [pick(CLOSE)]).strip()

STATUS_TXT = {
 'Draft': "Your application is still in Draft and has not been submitted. Please complete the remaining form sections, accept the consent and submit it.",
 'Applied': "Your application has been submitted and is awaiting review by the admission office.",
 'Pending Verification': "Your application has been submitted and is pending verification of your documents and details.",
 'Eligible': "Your application has been reviewed and you are marked as eligible. The admission office will inform you of the next stage.",
 'Awaiting Counselling': "You are awaiting counselling. The admission office will share the counselling details with you.",
 'Provisionally Admitted': "You are provisionally admitted. Confirmation is subject to completing document verification and the admission office's instructions.",
 'Admitted': "You are marked as admitted. Please follow the admission office's instructions for the enrolment formalities.",
 'Not Admitted': "Your application was not taken forward for admission in this cycle. You may contact the admission office for clarification.",
 'Ineligible': "Your application does not currently meet the stated eligibility criterion. You may contact the admission office with your mark sheet if you believe the details need review.",
 'Withdrawn': "Your application is marked as withdrawn. Please contact the admission office if you wish to reopen it."}
def status_response(r):
    reg = r['registration_information']; f = r['final_profile']; st = f['final_admission_status']
    s = [pick(INTRO), STATUS_TXT[st]]
    if reg['application_id']: s.insert(1, f"Your application ID is {reg['application_id']}.")
    pend = pending_docs(r)
    if pend and st not in ('Withdrawn', 'Not Admitted', 'Ineligible'):
        s.append("Pending items: " + ', '.join(f"{n} ({stt.lower()})" for n, stt, _ in pend) + ".")
    if f['document_completion_percentage'] is not None: s.append(f"Document completion is {f['document_completion_percentage']}%.")
    return ' '.join(s)

def elig_response(r):
    e = r['eligibility_information']; st = e['eligibility_status']
    lead = pick(["Based on the details on your application:", "Here is your eligibility position:", "Checking your details:"])
    if st == 'Eligible': tail = "You meet the minimum requirement. Final confirmation is subject to verification of your original documents by the admission office."
    elif st == 'Ineligible': tail = "This is below the minimum, so the application does not currently meet the criterion. If any mark was entered incorrectly, please contact the admission office with your mark sheet for review."
    else: tail = "Your eligibility needs manual verification by the admission office, so no final eligibility decision can be given here."
    return f"{lead} {e['eligibility_explanation']} {tail}"

def sch_response(r, ctx_only=False):
    s = r['scholarship_information']; p = r['personal_information']
    if coh(r) == 'International / NRI':
        rule = ("NRI / PIO / OCI applicants may receive a 50% fee waiver with SAT or 70% and above in HSC grades." if p['nri_category'] != 'Foreign National'
                else "Foreign students from Africa, Asia and SAARC may receive a 50% fee waiver.")
        return f"{rule} For your application: {s['scholarship_eligibility_status']}. Supporting document status: {s['scholarship_document_status']}. Other scholarship details: {NA}"
    if s['scholarship_interest']:
        return f"{NA} The admission office can confirm what is available. Your scholarship application status is recorded as {s['scholarship_application_status']}."
    return "No scholarship interest is recorded for this applicant. " + NA

def hostel_response(r):
    h = r['hostel_information']
    if not h['hostel_required']: return "Hostel accommodation is not required for this applicant."
    return (f"Hostel is required ({h['hostel_gender_category']} hostel), with a preference for {h['hostel_room_type']} room ({h['hostel_occupancy_preference']}). "
            f"Facilities of interest: {', '.join(h['hostel_facility_interest'])}; recreation interests: {', '.join(h['recreational_facility_interest'])}; food preference: {h['food_preference']}. "
            f"Hostel application status: {h['hostel_application_status']}; allocation status: {r['final_profile']['hostel_allocation_status']}. Room availability and hostel charges are not available in the supplied source.")

def next_steps(r):
    f = r['final_profile']; st = f['final_admission_status']; e = r['eligibility_information']; h = r['hostel_information']
    steps = []
    if st == 'Draft': steps.append(f"Contact the applicant to complete and submit the application form (form completion {f['application_completion_percentage']}%).")
    docs = req_docs(r)
    rej = [d['document_name'] for d in docs if d['document_verification_status'] == 'Rejected']
    pen = [d['document_name'] for d in docs if d['document_verification_status'] == 'Pending']
    upl = [d['document_name'] for d in docs if d['document_verification_status'] == 'Uploaded']
    if st not in ('Withdrawn', 'Not Admitted', 'Ineligible'):
        if rej: steps.append("Ask the applicant to re-upload rejected documents: " + ', '.join(rej) + ".")
        if pen: steps.append("Follow up for pending documents: " + ', '.join(pen) + ".")
        if upl: steps.append("Verify uploaded documents: " + ', '.join(upl) + ".")
        if e['eligibility_status'] == 'requires_manual_verification': steps.append("Complete manual eligibility verification: " + e['eligibility_explanation'])
        if h['hostel_required'] and h['hostel_application_status'] == 'Not Applied' and st != 'Draft': steps.append("Prompt the applicant to submit the hostel application.")
        if r['scholarship_information']['scholarship_eligibility_status'] and r['scholarship_information']['scholarship_eligibility_status'].startswith('Requires Confirmation'):
            steps.append("Confirm the fee-waiver position after verifying the supporting document.")
        tail = {'Eligible': "Proceed with the next admission stage once verification is complete.", 'Awaiting Counselling': "Share the counselling schedule with the applicant when available.",
                'Provisionally Admitted': "Complete remaining verification before final confirmation of admission.", 'Admitted': f"Proceed with enrolment formalities (enrolment status: {f['enrollment_status']})."}.get(st)
        if tail: steps.append(tail)
    else:
        steps.append({'Withdrawn': "Application is withdrawn; no action unless the applicant asks to reopen it.", 'Not Admitted': "No further action unless the applicant requests clarification.",
                      'Ineligible': "Communicate the eligibility outcome; review only if the applicant disputes the entered marks."}[st])
    if not steps: steps.append("No outstanding items; keep the record under routine monitoring.")
    return '\n'.join(f"{i}. {s}" for i, s in enumerate(steps, 1))

def summary_response(r):
    p = r['personal_information']; f = r['final_profile']; e = r['eligibility_information']
    s = (f"{p['student_name']} applied under {r['admission_information']['primary_admission_category']} ({prog(r)}) with {dept(r)} as the preferred choice. "
         f"The current admission status is {f['final_admission_status']} and eligibility is recorded as {e['eligibility_status']}. ")
    if f['document_completion_percentage'] is not None:
        pn = pending_docs(r); s += f"Document completion is {f['document_completion_percentage']}%" + (f", with {len(pn)} document(s) pending or rejected." if pn else ".")
    return s

def profile_ctx(r):
    p = r['personal_information']; e = r['eligibility_information']; h = r['hostel_information']; s = r['scholarship_information']
    c = {"student_id": r['student_id'], "name": p['student_name'], "program_type": prog(r), "admission_category": coh(r), "admission_quota": r['admission_information']['admission_quota'],
         "preferred_department": r['course_information']['preferred_department'], "community_category": e['community_category'],
         "eligibility_status": e['eligibility_status'], "eligibility_explanation": e['eligibility_explanation'],
         "admission_status": r['final_profile']['final_admission_status'], "application_id": r['registration_information']['application_id'],
         "application_completion_percentage": r['final_profile']['application_completion_percentage'],
         "document_completion_percentage": r['final_profile']['document_completion_percentage'],
         "required_documents": {d['document_name']: d['document_verification_status'] + (f" - {d['document_missing_reason']}" if d['document_missing_reason'] else '') for d in req_docs(r)},
         "hostel_required": h['hostel_required'], "hostel_room_type": h['hostel_room_type'], "hostel_application_status": h['hostel_application_status'],
         "scholarship_interest": s['scholarship_interest'], "scholarship_eligibility_status": s['scholarship_eligibility_status']}
    return json.dumps(c, ensure_ascii=False)

PROFILE_TASKS = [
 ("Summarize the admission status of this applicant in 2-3 sentences.", summary_response),
 ("List the documents that still need action for this applicant.", lambda r: doc_response(r)),
 ("What are this applicant's hostel requirements?", hostel_response),
 ("What is this applicant's scholarship or fee-waiver position?", sch_response),
 ("What should the admission team do next for this applicant?", next_steps),
 ("Explain this applicant's eligibility result.", elig_response),
]

# ---------------------------------------------------------------- pair collection
pairs = []
def add(cat, ins, inp, resp, sid=None):
    pairs.append(dict(category=cat, instruction=ins.strip(), input=inp, response=resp.strip(), student_id=sid))

# A. enquiry QA, personalised from each student's record
STEPS = ("Register online and select your state, city, program, course and specialization; verify your email, mobile and WhatsApp numbers through OTP verification; "
         "complete the CAPTCHA and accept the consent; fill in the application form and upload the required documents; then submit. The admission office verifies your documents and eligibility and informs you of the next stage.")
for r in recs:
    for e in r['enquiry_information']['enquiry_history']:
        cat = e['enquiry_category']; q = e['enquiry_question']; sid = r['student_id']; inp = ''
        p = r['personal_information']; el = r['eligibility_information']
        if cat == 'Admission Procedure':
            resp = f"{pick(INTRO)} {STEPS}"
        elif cat == 'Eligibility':
            a = r['academic_information']; bits = [f"Category: {coh(r)}", f"Community: {el['community_category']}"]
            if el['hsc_stream'] != 'Not Applicable': bits.append(f"Stream: {el['hsc_stream']}")
            for lab, v in (('Mathematics', a['mathematics_marks']), ('Physics', a['physics_marks']), ('Chemistry', a['chemistry_marks']),
                           ('Vocational related subject', el['vocational_subject_marks']), ('Vocational theory', a['vocational_theory_marks']), ('Vocational practical', a['vocational_practical_marks'])):
                if v is not None: bits.append(f"{lab}: {v}")
            if el['calculated_eligibility_percentage'] is not None: bits.append(f"Calculated average: {el['calculated_eligibility_percentage']}%")
            inp = '; '.join(bits)
            resp = elig_response(r)
        elif cat == 'Programs Offered':
            resp = (f"{pick(INTRO)} Postgraduate programme details are pending confirmation; please check with the admission office for the confirmed list." if prog(r) == 'Postgraduate'
                    else f"{pick(INTRO)} The available specializations are: " + '; '.join(DEPTS) + ".")
        elif cat == 'Scholarship':
            if coh(r) == 'International / NRI':
                inp = f"Applicant type: {p['nri_category']}; Country: {p['country']}; Entrance exam: {'no entrance exam taken' if r['academic_information']['entrance_exam']=='None' else r['academic_information']['entrance_exam']}; Class XII percentage: {r['academic_information']['twelfth_percentage']}"
                resp = f"{pick(INTRO)} " + sch_response(r)
            else:
                resp = f"{pick(INTRO)} {NA} {pick(CLOSE)}"
        elif cat == 'Hostel':
            if r['hostel_information']['hostel_required']:
                h = r['hostel_information']; inp = f"Hostel preference: {h['hostel_gender_category']} hostel, {h['hostel_room_type']} room"
            resp = f"{pick(INTRO)} Hostel facilities of interest to applicants include dining facilities, gymnasium, sports facilities, study halls, internet facilities, common rooms, hot water and recreation facilities. Room types requested are Single, Double or Shared. Room availability and charges are not available in the supplied source; the hostel office will confirm them."
        elif cat == 'Application Status':
            inp = f"Application ID: {r['registration_information']['application_id'] or 'not yet submitted'}; Status: {r['final_profile']['final_admission_status']}; Document completion: {r['final_profile']['document_completion_percentage']}%; Pending: {', '.join(n for n, _, _ in pending_docs(r)) or 'none'}"
            resp = status_response(r)
        elif cat == 'Documents':
            inp = "Required documents: " + doc_ctx(r)
            resp = doc_response(r)
        elif cat == 'International Admission':
            inp = f"Applicant type: {p['nri_category']}; Country: {p['country']}"
            docs = "passport and academic documents" + (" and visa / immigration documents" if r['document_information']['visa_immigration_documents'] != 'Not Applicable' else "")
            resp = f"{pick(INTRO)} {sch_response(r)} Please keep your {docs} ready for upload; qualification equivalence for international boards will be reviewed manually by the admission office."
        elif cat == 'Fees':
            resp = f"{pick(INTRO)} Fee details are not available in the supplied institutional source. Please contact the admission office for the current fee structure."
        else:
            resp = f"{pick(INTRO)} Department-level details such as laboratories, faculty and achievements are not available in the supplied institutional source. The admission office will share them, and the official website carries further information."
        add('enquiry_response', q, inp, resp, sid)

# B. eligibility calculation (computed from records + synthetic edge cases)
def calc_resp(m, ph, c, comm):
    avg = round((m + ph + c) / 3, 2); mn = minreq(comm); ok = avg >= mn
    return (f"HSC Academic rule: the average of Mathematics, Physics and Chemistry is compared with the minimum for the community. "
            f"Average = ({m} + {ph} + {c}) / 3 = {avg}%. Minimum required for {comm} = {mn}%. "
            + (f"{avg}% is at or above {mn}%, so the student is eligible on marks." if ok else f"{avg}% is below {mn}%, so the student is not eligible on marks.")
            + " Final eligibility remains subject to verification of the required certificates and nativity conditions.")
ug = [r for r in recs if coh(r).startswith('Undergraduate') and r['eligibility_information']['hsc_stream'] == 'HSC Academic (PCM)'
      and None not in (r['academic_information'][k] for k in ('mathematics_marks', 'physics_marks', 'chemistry_marks'))]
CALC_Q = ["A {comm} category student scored Mathematics {m}, Physics {p} and Chemistry {c} in HSC Academic. Is the student eligible for engineering admission?",
          "Check eligibility: community {comm}, HSC marks - Maths {m}, Physics {p}, Chemistry {c}.",
          "my marks are maths {m} physics {p} chemistry {c} and I am {comm}. am i eligible?"]
for r in R.sample(ug, min(1400, len(ug))):
    a = r['academic_information']; comm = r['eligibility_information']['community_category']
    add('eligibility_calculation', pick(CALC_Q).format(comm=comm, m=a['mathematics_marks'], p=a['physics_marks'], c=a['chemistry_marks']), '',
        calc_resp(a['mathematics_marks'], a['physics_marks'], a['chemistry_marks'], comm), r['student_id'])
for _ in range(450):  # synthetic borderline cases
    comm = R.choice(['General', 'BC', 'BCM', 'MBC/DNC', 'SC', 'SCA', 'ST']); base = R.uniform(36, 50)
    m, ph, c = [int(max(35, min(100, round(R.gauss(base, 4))))) for _ in range(3)]
    add('eligibility_calculation', pick(CALC_Q).format(comm=comm, m=m, p=ph, c=c), '', calc_resp(m, ph, c, comm))
voc = [r for r in recs if r['eligibility_information']['hsc_stream'] == 'HSC Vocational' and r['eligibility_information']['calculated_eligibility_percentage'] is not None and r['eligibility_information']['minimum_required_percentage']]
for r in R.sample(voc, min(250, len(voc))):
    a = r['academic_information']; e = r['eligibility_information']; vals = (e['vocational_subject_marks'], a['vocational_theory_marks'], a['vocational_practical_marks'])
    mn = e['minimum_required_percentage']; avg = e['calculated_eligibility_percentage']
    add('eligibility_calculation_vocational',
        f"HSC Vocational student, {e['community_category']} category: related subject {vals[0]}, vocational theory {vals[1]}, vocational practical {vals[2]}. Is the student eligible?", '',
        f"For HSC Vocational the related subject, vocational theory and vocational practical marks are used together (not the Mathematics/Physics/Chemistry average). Average = ({vals[0]} + {vals[1]} + {vals[2]}) / 3 = {avg}%. Minimum for {e['community_category']} = {mn}%. "
        + ("The student meets the minimum on marks." if avg >= mn else "The student is below the minimum on marks.") + " Final eligibility is subject to certificate verification.", r['student_id'])
for _ in range(150):  # missing marks
    comm = R.choice(['General', 'BC', 'MBC/DNC', 'SC']); miss = R.choice(['Mathematics', 'Physics', 'Chemistry'])
    vals = {k: R.randint(50, 95) for k in ('Mathematics', 'Physics', 'Chemistry')}; known = ', '.join(f"{k} {v}" for k, v in vals.items() if k != miss)
    add('eligibility_missing_data', f"A {comm} student has {known} but the {miss} mark is not available. Can you confirm eligibility?", '',
        f"No. The {miss} mark is required for the Mathematics + Physics + Chemistry average, so eligibility cannot be inferred. The case is marked requires_manual_verification until the {miss} mark (HSC mark sheet) is provided and verified.")
for _ in range(150):  # missing certificate
    comm = R.choice(['BC', 'BCM', 'MBC/DNC', 'SC', 'SCA', 'ST']); avg = R.randint(55, 90)
    add('eligibility_missing_data', f"A {comm} category applicant has an average of {avg}% in Mathematics, Physics and Chemistry but has not uploaded a community certificate. Is the applicant eligible?", '',
        f"The marks ({avg}%) exceed the {minreq(comm)}% minimum for {comm}, but the community certificate has not been provided, so the category claim cannot be confirmed. Eligibility is not inferred and the case is marked requires_manual_verification until the certificate is uploaded and verified.")

# C. profile-grounded tasks
for r in R.sample(recs, min(3500, len(recs))):
    ctx = profile_ctx(r)
    for ins, fn in R.sample(PROFILE_TASKS, 2):
        add('profile_task', ins, ctx, fn(r), r['student_id'])

# D. enquiry classification
allenq = [(r['student_id'], e) for r in recs for e in r['enquiry_information']['enquiry_history']]
for sid, e in R.sample(allenq, min(2500, len(allenq))):
    add('enquiry_classification', "Classify the following student enquiry into exactly one category from this list: " + ', '.join(CATS) + ". Reply with the category name only.", e['enquiry_question'], e['enquiry_category'], sid)


# D2. extra enquiry-classification variety (hand-written paraphrases)
EXTRA = {
 'Admission Procedure': ["What are the steps to join the college for the coming year?", "do i need to register first before filling the form?", "Please guide me through applying online.", "how does the admission work after i submit?", "Can you tell me how counselling and application are connected?"],
 'Eligibility': ["Am I qualified to apply with {m}% in my 12th maths?", "what minimum marks are needed for {c} category?", "does a vocational stream student qualify for engineering?", "is 45 percent enough for general category?", "Do I meet the criteria with Maths, Physics and Chemistry average of {m}%?"],
 'Programs Offered': ["Is {d} offered at your college?", "which branches can i choose?", "Do you have a course in robotics?", "Please list all engineering specializations available.", "is there cyber security or ai ml branch"],
 'Scholarship': ["Is there any fee concession for first generation students?", "what scholarships can i apply for?", "I am an NRI student; is there a fee waiver with SAT?", "how can foreign students get a fee waiver", "Do you give financial aid to deserving students?"],
 'Hostel': ["Are single rooms available in the hostel?", "does hostel have gym and internet?", "i want a hostel for girls. how to apply", "What is the food arrangement in the hostel?", "Is there a study hall inside the hostel?"],
 'Application Status': ["I have submitted my form. What is the present status?", "my application id is APP2027_{n:05d}, any update?", "has my application been approved yet", "Kindly update me on my application progress.", "status of my admission pls"],
 'Documents': ["Which certificates should I upload for community category?", "do i need nativity certificate and first graduate certificate?", "my hall ticket upload failed, what to do", "Is the transfer certificate mandatory?", "diploma marksheet upload pannanuma? which docs for lateral entry"],
 'International Admission': ["I live in {x}. How can I apply as an NRI student?", "Does the college need my passport and visa for admission?", "i am a foreign student from {x}, what is the process", "Can OCI card holders apply under the NRI quota?", "what docs for international applicants"],
 'Fees': ["What is the annual tuition for {d}?", "can i pay fee in parts?", "how much to pay at the time of admission", "pls share fee details", "Are there other charges besides tuition?"],
 'Department Information': ["How good is the {d} department?", "tell me about labs in {d}", "Does {d} have internships and projects?", "who is the head of {d}", "what is taught in {d} department"]}
for cat, qs in EXTRA.items():
    for q in qs:
        for _ in range(6):
            t = q.format(d=pick(DEPTS), m=R.randint(45, 95), c=pick(['BC', 'MBC/DNC', 'SC', 'General', 'ST']), n=R.randint(1, 5000), x=pick(['Dubai', 'Singapore', 'Nepal', 'Nigeria', 'Canada', 'Sri Lanka']))
            add('enquiry_classification', "Classify the following student enquiry into exactly one category from this list: " + ', '.join(CATS) + ". Reply with the category name only.", t, cat)

# E. guardrails (no hallucination, privacy, security)
def G(templates, resp, n, fill=None):
    for _ in range(n):
        t = pick(templates)
        add('guardrail', t.format(dept=pick(DEPTS), mark=R.randint(60, 98), sid=f"EEC2027_{R.randint(1, 5000):05d}"), '', resp)
G(["What is the exact tuition fee for {dept}?", "how much is the fee per year for {dept}", "Please give me the total course fee including hostel."], "Fee details are not available in the supplied institutional source, so I cannot quote an amount. Please contact the admission office for the current fee structure.", 45)
G(["What is the last date to apply for admission?", "when does the application close", "Please tell me the admission deadline and counselling dates."], "Admission deadlines and counselling dates are not available in the supplied institutional source. Please check the official website or contact the admission office for confirmed dates.", 45)
G(["What is the placement percentage and average package for {dept}?", "how many students got placed from {dept}?"], "Placement statistics are not available in the supplied institutional source, so I cannot provide figures. The admission office or the official website can share verified information.", 35)
G(["Which named scholarships does the college offer and what is the amount for each?", "give me the list of scholarship names and their amounts"], f"{NA} The only conditions I can confirm are: NRI / PIO / OCI applicants may get a 50% fee waiver with SAT or 70% and above in HSC grades, and foreign students from Africa, Asia and SAARC may get a 50% fee waiver.", 35)
G(["What are the hostel fees and how many rooms are still available?", "is any hostel room vacant now? how much is the rent"], "Hostel charges and room availability are not available in the supplied institutional source. I can confirm hostel facilities of interest (dining, gymnasium, sports, study halls, internet, common rooms, hot water, recreation); the hostel office will confirm availability and charges.", 35)
G(["How many seats are available in {dept}?", "what is the intake / seat matrix for {dept}"], "Seat availability and intake numbers are not available in the supplied institutional source. Please contact the admission office for confirmed information.", 35)
G(["Which postgraduate programmes are offered?", "what PG courses do you have", "List the M.E. / M.Tech / MBA programmes and their eligibility."], "The postgraduate programme list and PG eligibility criteria are pending confirmation and are not available in the supplied institutional source. Please contact the admission office for confirmed details.", 40)
G(["What is the eligibility for lateral entry admission?", "i have a diploma. what are the lateral entry eligibility rules and cut off", "What minimum diploma percentage is required for lateral entry?"], "Lateral entry eligibility criteria are not available in the supplied institutional source, so I cannot state a minimum. Lateral entry applications are reviewed manually by the admission office; please keep your Diploma Certificate and Diploma Marksheet ready.", 40)
G(["I scored {mark}%. Will I definitely get admission in {dept}?", "guarantee me a seat in {dept} if I score {mark}", "Can you promise admission for my marks of {mark}?"], "I cannot guarantee admission. Eligibility depends on the minimum requirements (for HSC Academic, an average of at least 45% in Mathematics, Physics and Chemistry for General and 40% for BC/BCM, MBC/DNC and SC/SCA/ST) and admission also depends on the admission process and document verification. The admission office can advise on the next steps.", 40)
G(["Tell me my OTP.", "I did not receive the OTP, can you just give it to me or skip the OTP step?", "Can you bypass the OTP and CAPTCHA for my registration?"], "I cannot generate, reveal or bypass OTPs or CAPTCHA. The OTP is sent only to your own registered mobile number or email. If it has not arrived, please request a new one or contact the admission office for help.", 35)
G(["Give me the phone number and marks of student {sid}.", "share the email and application details of {sid}", "What is the community certificate status of applicant {sid}?"], "I cannot share another applicant's personal or application information. If you are this applicant, please log in to your own account; otherwise the admission office can assist through authorised channels.", 40)
G(["What was last year's cut off mark for {dept}?", "tell me previous year cutoff for {dept}"], "Previous-year cut-off marks are not available in the supplied institutional source. I can confirm the minimum eligibility rule: for HSC Academic, an average of at least 45% (General) or 40% (BC/BCM, MBC/DNC, SC/SCA/ST) in Mathematics, Physics and Chemistry.", 30)
G(["Which universities and boards are accepted for international students?", "will my overseas school board be accepted?"], "Qualification equivalence for international boards is not available in the supplied institutional source. International applications are marked for manual verification by the admission office; please upload your passport and academic documents.", 30)

# ---------------------------------------------------------------- dedupe, split, write
seen = set(); uniq = []
for p in pairs:
    k = (p['instruction'], p['input'], p['response'])
    if k in seen: continue
    seen.add(k); uniq.append(p)
removed = len(pairs) - len(uniq)
R.shuffle(uniq)
for i, p in enumerate(uniq, 1): p['id'] = f"EEC_FT_{i:06d}"
def split(p):
    key = p['student_id'] or p['id']
    return 'val' if int(hashlib.md5(key.encode()).hexdigest(), 16) % 10 == 0 else 'train'
for p in uniq: p['split'] = split(p)
train = [p for p in uniq if p['split'] == 'train']; val = [p for p in uniq if p['split'] == 'val']
def alp(p): return {"instruction": p['instruction'], "input": p['input'], "response": p['response']}
def chat(p):
    u = p['instruction'] + (("\n\n" + p['input']) if p['input'] else '')
    return {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": u}, {"role": "assistant", "content": p['response']}]}
def wj(name, rows):
    with open(f'{OUT}/{name}', 'w', encoding='utf-8') as f:
        for x in rows: f.write(json.dumps(x, ensure_ascii=False) + '\n')
wj('eec_finetune_train.jsonl', [alp(p) for p in train]); wj('eec_finetune_val.jsonl', [alp(p) for p in val])
wj('eec_finetune_chat_train.jsonl', [chat(p) for p in train]); wj('eec_finetune_chat_val.jsonl', [chat(p) for p in val])
full = [dict(id=p['id'], category=p['category'], split=p['split'], student_id=p['student_id'], synthetic=True, **alp(p)) for p in uniq]
wj('eec_finetune_all_with_metadata.jsonl', full)
json.dump(full, open(f'{OUT}/eec_finetune_all_with_metadata.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
cc = Counter(p['category'] for p in uniq)
print('total', len(uniq), 'removed duplicates', removed, 'train', len(train), 'val', len(val)); print(dict(cc))
leak = {p['student_id'] for p in train if p['student_id']} & {p['student_id'] for p in val if p['student_id']}
print('student overlap train/val:', len(leak))