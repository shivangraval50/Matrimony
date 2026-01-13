from twilio.rest import Client
from twilio.base.exceptions import TwilioRestException
import time
import os


def execute_flow(to_number, account_sid, auth_token, flow_sid, from_number):
    """
    Execute a Twilio Studio Flow for a given phone number.

    All credentials must be provided via environment variables.
    """

    try:
        print("Initializing Twilio client...")
        client = Client(account_sid, auth_token)

        # Verify flow exists
        try:
            flow = client.studio.v2.flows(flow_sid).fetch()
            print(f"Found flow: {flow.friendly_name}")
        except TwilioRestException as e:
            print(f"Error finding flow: {e}")
            return None

        print(f"Executing flow to {to_number}...")
        execution = client.studio.v2.flows(flow_sid).executions.create(
            to=to_number,
            from_=from_number,
            parameters={
                "customer_number": to_number
            }
        )

        print(f"Execution SID: {execution.sid}")
        print(f"Initial status: {execution.status}")

        time.sleep(5)
        updated_execution = client.studio.v2.flows(flow_sid).executions(
            execution.sid
        ).fetch()

        print(f"Status after 5 seconds: {updated_execution.status}")

        return {
            "status": updated_execution.status,
            "execution_sid": execution.sid,
            "date_created": execution.date_created,
            "url": execution.url,
            "flow_name": flow.friendly_name,
        }

    except TwilioRestException as e:
        return {
            "error": True,
            "message": e.msg,
            "code": e.code,
            "status": e.status,
        }

    except Exception as e:
        return {
            "error": True,
            "message": str(e),
        }


if __name__ == "__main__":
    # Read credentials ONLY from environment variables
    ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
    AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
    FLOW_SID = os.getenv("TWILIO_FLOW_SID")
    FROM_NUMBER = os.getenv("TWILIO_FROM_NUMBER")

    if not all([ACCOUNT_SID, AUTH_TOKEN, FLOW_SID, FROM_NUMBER]):
        raise RuntimeError(
            "Missing one or more required environment variables: "
            "TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FLOW_SID, TWILIO_FROM_NUMBER"
        )

    to_number = "+919265498876"  # example destination

    result = execute_flow(
        to_number=to_number,
        account_sid=ACCOUNT_SID,
        auth_token=AUTH_TOKEN,
        flow_sid=FLOW_SID,
        from_number=FROM_NUMBER,
    )

    print("Final Result:")
    print(result)
