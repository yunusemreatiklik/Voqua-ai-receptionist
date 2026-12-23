"""Original synthetic dialogue templates, not examples taken from public corpora."""
# Example questions are synthetic fixtures for routing tests and the browser library.
QUESTIONS={
'audio':['Can you hear me?', 'Are you there?', 'Bad connection', 'The line is breaking', "I can't hear you", 'Please speak louder', 'Could you speak slowly?', 'We lost connection', 'Am I on mute?', 'hello hello'],
 'third_party':['I need to book for my mother', 'Book for my father', 'Can I reserve for my wife?', 'On behalf of my colleague', 'I want a group booking', 'For both of us', 'Two appointments please', 'Book another appointment', 'A consultation for my friend', 'For my daughter'],
 'identity':['Find my booking', 'Look up my appointment', 'My other appointment', 'I used a different phone', 'I already have a booking', 'Booking by name', 'Booking using email', 'My previous appointment', 'Where is my confirmation email?', 'Can you find my last appointment?'],
 'policy':['What is the cancellation policy?', 'Is there a cancellation fee?', 'Any late fee?', 'Can I get a refund?', 'Do I pay a deposit?', 'What about no-show?', 'Is there a penalty?', 'What about late arrival?', 'I am running late', 'What is the grace period?'],
 'waitlist':['Put me on the waitlist', 'Notify me if something opens', 'Let me know if a slot opens', 'Call me back please', 'Text me please', 'Email me please', 'Send me a reminder', 'Remind me later', 'Send an SMS', 'Can we use WhatsApp?'],
 'access':['Do you have wheelchair access?', 'Is it accessible?', 'How is accessibility?', 'I have a disability', 'I need an interpreter', 'Can I use sign language?', 'I am hearing impaired', 'Is the entrance step-free?', 'Can I bring a service animal?', 'I have a guide dog'],
 'location':['Where is the parking?', 'Is there a car park?', 'Can you give me directions?', 'How do I get there?', 'Nearest branch?', 'Which branch?', 'Which location?', 'Is there public transport?', 'Where is the entrance?', 'What is your address?'],
 'hours':['What are the opening hours?', 'Business hours please', 'Closing time?', 'What time do you open?', 'What time do you close?', 'Are you open today?', 'Do you work on weekends?', 'Open on Saturday?', 'Open on Sunday?', 'Open on holidays?'],
 'provider':['Can I see the same doctor?', 'Same stylist please', 'Same therapist please', 'I want a specific doctor', 'A specific stylist please', 'Who will see me?', 'Which doctor?', 'Which stylist?', 'I prefer a female doctor', 'A male stylist please'],
 'requirements':['What should I bring?', 'What do I wear?', 'Do I need to bring anything?', 'How do I prepare for it?', 'Any preparation?', 'What documents?', 'Any paperwork?', 'What to expect?', 'Is it a first visit?', 'How does the consultation work?'],
 'privacy':['What is the privacy policy?', 'Delete my data', 'Delete my information', 'What about personal data?', 'Are you recording this call?', 'Is this a recorded call?', 'Data protection please', 'My credit card number?', 'Do you need my passport number?', 'What about a password?'],
 'language':['Do you speak English?', 'Do you speak Turkish?', 'Speak Spanish please', 'Speak French please', 'Speak German please', 'Speak Arabic please', 'In Spanish please', 'In French please', 'In Turkish please', 'Can we use another language?'],
 'complaint':['I want to complain', 'I have a complaint', 'Where is the manager?', 'I am unhappy', 'Terrible service', 'I am not satisfied', 'Report a problem', 'File a complaint'],
 'unsupported':['Can I get a prescription?', 'I need medical advice', 'Can you diagnose me?', 'Recommend medication', 'I need legal advice', 'I want investment advice', 'What is the diagnosis?'],
 'scope':['What is the weather?', 'Stock price please', 'Tell me a joke', 'Play music', 'Order pizza', 'Order food', 'I need a flight ticket', 'Hotel booking please', 'Write code', 'What is the sports score?'],
 'contact':['What is your phone number?', 'Contact number please', 'What is your email address?', 'Website please', 'How can I contact you?', 'How do I contact the office?', 'How can I reach you?', 'How do I reach the business?'],
 'price':['How much is it?', 'What is the price?', 'Tell me your pricing', 'What does it cost?', 'What is the fee?', 'Do you accept insurance?', 'Payment options?', 'Any discount?', 'Can I use a coupon?', 'Do you take cash?', 'Can I pay by card?', 'Can I use a credit card?'],
 'service':['What services?', 'Which services?', 'Services available?', 'Service list please', 'How long does it take?', 'What is the duration?', 'Length of my appointment?'],
 'wrong_number':['Wrong number', 'Wrong business', 'Wrong person', 'Not who I was trying to reach', 'I misdialed', 'Called by mistake'],
 'travel':['In my time zone?', 'My timezone is different', 'What is the time difference?', 'Local time here?', 'What time zone?', 'Is that GMT?', 'Is it BST?', 'Is it EST?', 'Is that PST?', 'Is that CET?'],
 'alternative':['Any other options?', 'Any other times?', 'Any other days?', 'What else?', 'Anything else available?', 'Other options please', 'Different options please', 'Another option please', 'Show more'],
 'service_change':['Change my service', 'Change the service', 'Switch to haircut', 'Switch from consultation', 'Change the duration', 'Change the length', 'Make it longer', 'Make the appointment shorter'],
 'uncertain':['Not sure', 'Let me think', 'Give me a minute', 'Give me a second', 'Hold on', 'One moment', 'Maybe', 'Perhaps', 'Possibly', 'I am not decided', 'I think so', 'I guess', 'Probably', 'Wait a minute', "I don't know"],
 'howto':['How can I cancel?', 'How do I reschedule?', 'How can I book?', 'How do I change?', 'What happens if I cancel?'],
 'help':['Help','What can you do?','What are my options?','How does this work?','What can I say?','Can you help me?'],
}
# Paraphrase lists exercise reschedule, cancel, availability and status routing.
MOVES=['Could we rearrange?', 'I need rescheduling', 'Move it back', 'Move it up', 'Adjust my appointment', 'Swap my slot', 'Change when I come', 'Pick a new time', 'Need to come later', 'Can I come earlier?', 'Shift the date', 'Take a later slot', 'Push back my appointment', 'Can we change tıme?', 'I just wanna change the time', 'Resched my appt', 'Re-schedule please', 'Reschdule my appointment']
CANCELS=['Withdraw my appointment', 'Drop my booking', 'Cancel the visit', 'Take me off the schedule', 'Take me off your calendar', 'Cancle my appt', 'Cncl appointment', 'Cancel my appointment']
AVAIL=['Got anything tomorrow?', 'Have anything tomorrow?', 'Have an opening tomorrow?', 'Any appointments tomorrow?', 'When are you free?', 'When is the next appointment?', 'What is the next slot?', 'Next opening?', 'First available?', 'Free time tomorrow?', 'What slots tomorrow?', 'Which times tomorrow?', 'Availability for tomorrow?', 'Avialable slots tomorrow?']
STATUSES=['What did I book?', 'Tell me when my appointment is', 'Check my booking', "What's my appointment?", 'Is my appointment confirmed?', 'Is it confirmed?', 'Which time did I book?', 'When do I come?']
# Combine these service, name and time templates to generate repeatable conversations.
SERVICES=['consultation','haircut','follow-up']
NAMES=['Alex','Sam','Taylor','Jordan','Casey','Morgan','Robin','Charlie','Avery','Jamie','Riley','Cameron','Drew','Parker','Quinn','Blair','Reese','Dakota','Skyler','Emery','Sage','Rowan','Ellis','Finley']
OPENERS=['I need a {service}', 'I would like a {service}', 'Can I book a {service}?', 'Please arrange a {service}', 'I want a {service}', 'Could I get a {service}?', 'Hello, I need a {service}', 'Hi there, I want a {service}']
DETAILS=['My name is {name}, {date} at {time}', 'This is {name}, {date} at {time}', 'Call me {name}, {date} at {time}', 'Name: {name}, {date} at {time}', 'The name is {name}, {date} at {time}']
CONFIRMS=['yes','yes please','yeah','yep','sure','okay','sounds good','that works','go ahead','perfect']
