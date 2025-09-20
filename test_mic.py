import sounddevice as sd
import time

def test_microphone():
    """
    A simple function to test if the microphone is capturing audio.
    It prints messages to the console to show it's working.
    """
    # Define the duration of the recording in seconds
    duration = 5
    
    print("-------------------------------------------")
    print(f"This script will listen for {duration} seconds.")
    print("Speak into your microphone now.")
    print("recording...")

    # The sounddevice library doesn't have a simple "record for X seconds" function,
    # so we'll just sleep the script for the duration to simulate a recording period.
    # In the next step, we'll actually process the audio stream.
    # This test is just to confirm the setup is correct and doesn't crash.
    
    # A dummy recording call to ensure the device can be opened.
    # We create a silent stream just to check for errors.
    try:
        with sd.InputStream(channels=1):
            time.sleep(duration)
    except Exception as e:
        print(f"\nAn error occurred: {e}")
        print("Could not access the microphone.")
        print("Please check if the microphone is plugged in and recognized.")
        print("You can check with the command: arecord -l")
        print("-------------------------------------------")
        return

    print("...done.")
    print("If you didn't see any errors, your microphone is likely working!")
    print("-------------------------------------------")

if __name__ == '__main__':
    test_microphone()
