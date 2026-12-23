"""Cal.com v2 adapter; local scheduling is handled transactionally by the service."""
from datetime import datetime, timedelta, timezone
import httpx

class Rejected(Exception):
    """Explicit provider rejection: no confirmed appointment."""
class UnknownOutcome(Exception):
    """Remote result uncertain; do not blindly retry."""

class CalCalendar:
    def __init__(self, event_type: int, email: str, key: str = '', transport=None):
        # Reject incomplete test-calendar configuration before sending requests.
        if event_type <= 0 or '@' not in email:
            raise ValueError('Configure a dedicated test event ID and controlled test email')
        self.event_type, self.email, self.key, self.transport = event_type, email, key, transport

    def book(self, state: dict, call_id: str, zone: str) -> str:
        # Convert the chosen appointment to UTC for the external API.
        start = datetime.fromisoformat(state['start']).astimezone(timezone.utc)
        # Build the JSON payload from validated booking details and configured test email.
        payload = {'eventTypeId': self.event_type, 'start': start.isoformat().replace('+00:00','Z'),
                   'attendee': {'name': state['name'], 'email': self.email, 'timeZone': zone, 'language':'en'},
                   'metadata': {'source':'voqua-candidate-demo', 'call_id':call_id, 'service':state['service']}}
        # Select the API version and include credentials only when configured.
        headers = {'cal-api-version':'2024-08-13'}
        if self.key: headers['Authorization'] = 'Bearer '+self.key
        # Use a bounded HTTP timeout and do not follow redirects.
        try:
            with httpx.Client(timeout=10, transport=self.transport, follow_redirects=False) as c:
                response = c.post('https://api.cal.com/v2/bookings', headers=headers, json=payload)
        except httpx.HTTPError as exc:
            raise UnknownOutcome() from exc
        # Separate explicit rejection from an uncertain remote outcome.
        if response.status_code in (400,401,403,404,409,422,429):
            raise Rejected()
        if not response.is_success: raise UnknownOutcome()
        try:
            # Verify the remote status, booking UID and exact requested 30-minute slot.
            body = response.json(); data = body['data']
            actual_start = datetime.fromisoformat(data['start'].replace('Z','+00:00'))
            actual_end = datetime.fromisoformat(data['end'].replace('Z','+00:00'))
            if (body['status'] != 'success' or data['status'] != 'accepted' or not isinstance(data['uid'],str)
                or not data['uid'] or actual_start != start or actual_end != start+timedelta(minutes=30)):
                raise UnknownOutcome()
            return data['uid']
        except (KeyError,ValueError,TypeError,AttributeError) as exc:
            raise UnknownOutcome() from exc

    def _request(self, method, path, version, **kwargs):
        # Share versioned HTTP request handling across cancellation, rescheduling and slots.
        headers={'cal-api-version':version}
        if self.key: headers['Authorization']='Bearer '+self.key
        try:
            with httpx.Client(timeout=10,transport=self.transport,follow_redirects=False) as c:
                r=c.request(method,'https://api.cal.com/v2/'+path,headers=headers,**kwargs)
        except httpx.HTTPError as exc: raise UnknownOutcome() from exc
        # Handle known provider errors without claiming a calendar write succeeded.
        if r.status_code in (400,401,403,404,409,422,429): raise Rejected()
        if not r.is_success: raise UnknownOutcome()
        try:
            body=r.json()
            if body['status']!='success': raise UnknownOutcome()
            return body['data']
        except (KeyError,ValueError,TypeError) as exc: raise UnknownOutcome() from exc

    def reschedule(self,uid,start):
        from urllib.parse import quote
        # Encode the booking UID in the URL and send the new UTC timestamp.
        d=datetime.fromisoformat(start).astimezone(timezone.utc)
        data=self._request('POST','bookings/'+quote(uid,safe='')+'/reschedule','2026-02-25',json={'start':d.isoformat().replace('+00:00','Z'),'reschedulingReason':'Synthetic caller requested a new time'})
        try:
            # Verify the replacement appointment before returning its UID.
            if data['status']!='accepted' or not isinstance(data['uid'],str) or not data['uid'] or datetime.fromisoformat(data['start'].replace('Z','+00:00'))!=d or datetime.fromisoformat(data['end'].replace('Z','+00:00'))!=d+timedelta(minutes=30): raise UnknownOutcome()
            return data['uid']
        except (KeyError,ValueError,TypeError,AttributeError) as exc: raise UnknownOutcome() from exc

    def cancel(self,uid):
        from urllib.parse import quote
        # Cancel only the booking identified by the stored provider UID.
        data=self._request('POST','bookings/'+quote(uid,safe='')+'/cancel','2026-02-25',json={'cancellationReason':'Synthetic caller requested cancellation'})
        try:
            if data['uid']!=uid or data['status'] not in ('cancelled','canceled'): raise UnknownOutcome()
        except (KeyError,TypeError) as exc: raise UnknownOutcome() from exc

    def slots(self,start,end,zone):
        # Fetch available slots without making any booking.
        data=self._request('GET','slots','2024-09-04',params={'eventTypeId':self.event_type,'start':start.isoformat(),'end':end.isoformat(),'timeZone':zone})
        try:
            result=[]
            # Flatten returned slots, validate timezone offsets and remove duplicates.
            for entries in data.values():
                for item in entries:
                    d=datetime.fromisoformat(item['start'].replace('Z','+00:00'))
                    if d.tzinfo is None: raise ValueError('missing offset')
                    if start<=d<end: result.append(d.astimezone(timezone.utc))
            return sorted(set(result))
        except (KeyError,TypeError,ValueError,AttributeError) as exc: raise UnknownOutcome() from exc
