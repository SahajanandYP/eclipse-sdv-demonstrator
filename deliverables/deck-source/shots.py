# Shoot plan for the final video: one data set drives the script document and the animated shoot guide.
# beats: (start s, end s, what to show / do)   panels: what each of the four views shows in this scene

SCENES = [
 dict(id='0', title='Introduction', secs=45, kind='slides',
  panels=None,
  beats=[(0, 10, 'Title slide. Say hello and who you are'), (10, 30, 'Slide: "The architecture at a glance"'), (30, 45, 'Say the four views you will see in every use case')],
  actions=['Record the screen with the slides, and your voice. No camera needed.'],
  voice='Hello, and welcome. We are the KLE Tech University team, and this is our project with our industry partner: a software-defined vehicle built on open-source Eclipse projects. In this video we show a real drive-by-wire skateboard, the hardware connected to it, and eight use cases, from live telemetry to safe updates and an AI assistant. For each one, you will see four views at the same time: the dashboard in the vehicle, the Jetson hub, the owner\'s phone, and the driver\'s point of view. And we will explain how the data travels. Let us begin.',
  comm='Show the slide "The architecture at a glance": vehicle, internet, hub, people. Say once: the vehicle always calls out, so nothing is opened on it.'),
 dict(id='1', title='The hardware on the skateboard', secs=120, kind='camera',
  panels=None,
  beats=[(0, 15, 'Wide shot of the whole skateboard'), (15, 40, 'Close-up: drive-by-wire controller and the CAN wires'), (40, 65, 'Close-up: PEAK PCAN-USB adapter and the USB cable to the laptop'), (65, 85, 'Close-up: steering controller and its network cable (Modbus)'), (85, 105, 'The laptop with the VM, then the Jetson hub'), (105, 120, 'The phone with the app. Wide shot again')],
  actions=['Hold each shot still for the full time. Move slowly between parts.', 'Point with a finger or a pen at each part while you name it.', 'Say the part names exactly as in the script. If a part has a label on it, show the label.', 'Confirm how the steering controller is connected to the laptop (network cable or switch) before you shoot, and say it that way.'],
  voice='This is our test vehicle, a drive-by-wire skateboard, called APM-DBW-01. [Point to the skateboard.] Its drive-by-wire controller sends the vehicle status on a CAN bus at five hundred kilobits per second: speed, battery level, gear and the brake. [Point to the CAN wires.] Here, the CAN bus connects to a PEAK PCAN-USB adapter. It only listens. It never sends anything on the bus. The adapter plugs into this laptop by USB. [Point to the laptop.] On the laptop, VMware runs the vehicle computer: an Eclipse Leda image, version three point two point zero. The USB adapter is passed into that virtual machine. The steering angle comes from a separate steering controller. [Point to it.] We read it over the network with Modbus TCP, and again, only read. We never write to the vehicle. [Point to the Jetson.] This is the hub: an NVIDIA Jetson AGX Orin. It runs our fleet services and the AI assistant. The vehicle, the Jetson and the phone only need the internet. They do not have to be on the same network. The vehicle calls out to the Jetson through one secure public address, so we open no port on the vehicle. [Point to the phone.] And this is the owner\'s phone, with our app. That is all the hardware: skateboard, adapter, laptop, Jetson and phone.',
  comm='Name the chain in order while the camera follows it: skateboard, CAN wires, PCAN-USB adapter, laptop and VM, internet, Jetson, phone.'),
 dict(id='2', title='Use case 1: live telemetry', secs=90, kind='usecase',
  panels=dict(dash='Local cockpit: speed, steering, battery, gear', jetson='Jetson: live messages arriving (fleet console live view or hub log)', phone='Owner app: Live tab, gauges moving', pov='Driver and the wheel: shift, drive slowly, steer'),
  beats=[(0, 15, 'Cut-in: the block diagram slide. Say the path'), (15, 30, 'Show the four views. Driver ready'), (30, 70, 'Driver: shift to D, drive slowly, turn the wheel left and right'), (70, 90, 'Stop, shift to N. Say what you saw')],
  actions=['Wheels clear of people. Drive slowly, a few seconds only.', 'Say "now" when the driver shifts, so the editor can line the four views up.'],
  voice='Use case one: live telemetry. You see four views: the dashboard in the vehicle, the Jetson hub, the owner\'s phone, and the driver. Watch the driver. [Driver shifts to drive and moves slowly.] The speed changes on all three screens, almost at the same time. Here is the path. The skateboard sends CAN frames. Our can-feeder reads them, and the steering angle over Modbus, and gives every value a standard name from the COVESA vehicle signal specification. The values go into the KUKSA data broker. The Velocitas gateway app reads them and publishes a summary every second, and changes up to twenty times a second, to the local MQTT broker. Our uplink service sends it to the Jetson over MQTT with TLS, through the internet. The Jetson API keeps the latest state and pushes it to the phone with a WebSocket. [Driver turns the wheel.] The steering angle moves on the dashboard and on the phone. Everything on the phone came over the internet.',
  comm='CAN and Modbus, can-feeder (VSS names), KUKSA, Velocitas gateway, local MQTT, uplink, internet (MQTT over TLS), hub API, WebSocket, phone.'),
 dict(id='3', title='Use case 2: fleet management', secs=60, kind='usecase',
  panels=dict(dash='Fleet console: vehicle online, then offline, then online', jetson='Jetson: the hub running (containers up)', phone='Owner app: Home, status and the offline state', pov='The laptop: power off and start the vehicle VM'),
  beats=[(0, 15, 'Show the vehicle online on the console and the phone'), (15, 40, 'Power off the vehicle VM: it shows offline'), (40, 60, 'Start the VM: back online. Cut the waiting')],
  actions=['Cut the boot wait in the edit; say "and a minute later".'],
  voice='Use case two: fleet management. A vehicle does not need to be registered by hand. When it starts, it connects to the hub by itself, and it appears in the fleet console. Here the vehicle is online, on the console and on the phone. Now we switch off the vehicle computer. [Power off the VM.] The hub notices, because the vehicle left a message called a Last Will when it connected. The console and the phone now show offline. [Cut.] We start it again, and it comes back by itself. The vehicle always calls out, so we never change anything on its network. And an owner only sees the vehicles linked to their own account.',
  comm='Vehicle connects out over MQTT with a persistent session and a Last Will. The hub turns that into online or offline and pushes it to every screen.'),
 dict(id='4', title='Use case 3: remote diagnostics', secs=90, kind='usecase',
  panels=dict(dash='Local cockpit: readings stop when the CAN adapter is unplugged', jetson='Jetson: the diagnostic request and answer (hub log)', phone='Owner app: Health, Technical details, Run vehicle check', pov='The CAN adapter: unplug and plug back'),
  beats=[(0, 15, 'Phone: Health banner, open Technical details'), (15, 35, 'Run vehicle check. Explain the request path'), (35, 65, 'Unplug the CAN adapter: the fault appears'), (65, 90, 'Plug back: the fault clears. Mention OpenSOVD')],
  actions=['Rehearse the unplug first and say what you actually see. The fault code is F-CAN-SILENT and it should appear within a few seconds.', 'Do this with the vehicle standing still.'],
  voice='Use case three: remote diagnostics. On the phone, open Health. The banner says everything is fine, in plain words. Behind it, in Technical details, we can run a vehicle check. [Tap Run vehicle check.] The phone asks the hub. The hub checks that this account may see the vehicle, and sends a request over MQTT to the diagnostics agent on the vehicle. The agent looks at the containers, the services, the data broker and the CAN interface, and answers over the same path. This is read-only: the owner can look, but cannot change anything. Now we create a fault. [Unplug the CAN adapter.] After a few seconds the vehicle raises the fault F-CAN-SILENT. The phone hides the readings, and the Health banner changes to a problem, explained in plain words. [Plug it back.] The data returns and the fault clears by itself. The vehicle also offers the standard OpenSOVD interface for diagnostic tools.',
  comm='Phone to hub API, MQTT request to the diagnostics agent, MQTT answer back, hub API, phone. Faults are raised by the agent and clear by themselves.'),
 dict(id='5', title='Use case 4: app update, no restart', secs=90, kind='usecase',
  panels=dict(dash='Local cockpit: keeps running, then the cockpit app restarts alone', jetson='Jetson: fleet console, Desired state and update status', phone='Owner app: Updates, offer, Install when parked', pov='Driver: the vehicle stays on, no reboot'),
  beats=[(0, 20, 'Console: declare the new cockpit version'), (20, 40, 'Phone: update offered, nothing installed yet'), (40, 70, 'Tap Install when parked. The container swaps, no reboot'), (70, 90, 'New version on the phone and the console')],
  actions=['Have the new app version published and tested before you record.'],
  voice='Use case four: updating an app without restarting the vehicle. In the fleet console, the operator declares that this vehicle should run a new version of the cockpit app. Eclipse Symphony keeps that desired state, and our bridge turns it into an update offer in hawkBit. The update agent on the vehicle downloads the new container image from our registry and checks it. Then it waits. On the phone, the owner sees: an update is ready, and nothing is installed until they agree. [Tap Install when parked.] Kanto starts the new container and retires the old one. The vehicle does not restart, and the telemetry keeps flowing. [Show the new version.] The new version is reported back to hawkBit and to the app.',
  comm='Symphony desired state, bridge, hawkBit offer, vehicle update agent (polls over HTTPS), registry image, owner consent, Kanto swaps the container, status back over MQTT.'),
 dict(id='6', title='Use case 5: OS update with consent', secs=120, kind='usecase',
  panels=dict(dash='Local cockpit: shows the restart and the new version', jetson='Jetson: hawkBit and console, update steps', phone='Owner app: Updates, install, restart, new version', pov='Driver: shift to Neutral, then the restart'),
  beats=[(0, 20, 'Console: publish the OS bundle. Phone: download in the background'), (20, 45, 'Shift to Neutral. Tap Install when parked'), (45, 75, 'Explain slots A and B. Cut the waiting'), (75, 100, 'Restart now. Trial boot and health check'), (100, 120, 'New version on the phone and the console')],
  actions=['Do a full dry run first and time it. Cut all waiting in the edit.', 'Battery must be 30 percent or more, vehicle in Neutral and standing still.'],
  voice='Use case five: updating the whole operating system, with the owner\'s consent. The operator publishes a signed update bundle in hawkBit. The vehicle downloads it in the background, while it works normally. The owner is told: an update is ready. Nothing is installed until the owner says so, and only when it is safe: the vehicle in Neutral, standing still, the battery at thirty percent or more, and data flowing. [Shift to Neutral. Tap Install when parked.] The vehicle has two copies of the system, slot A and slot B. RAUC writes the new system into the spare slot, and the running system is not touched. The new version starts only when the owner chooses to restart. [Tap Restart now and confirm.] The vehicle boots once into the new slot, on trial. Our health check then looks at the data broker, the local messaging, the apps and the data path. Only when all of them are fine, the new slot becomes permanent. [Show the new version.] Here is the new version, running.',
  comm='hawkBit offer, update agent downloads (resumable), status on MQTT, owner decision on MQTT, RAUC installs into the spare slot, one-shot boot, health check, result back to hawkBit and the app.'),
 dict(id='7', title='Use case 6: automatic rollback', secs=90, kind='usecase',
  panels=dict(dash='Local cockpit: the restart, then the old system returns', jetson='Jetson: hawkBit shows the failed update', phone='Owner app: "Your previous version was restored"', pov='Driver: vehicle in Neutral, standing still'),
  beats=[(0, 20, 'Publish the release that is built to fail'), (20, 45, 'Owner agrees and restarts'), (45, 75, 'Health check fails; the old system returns. Cut the waiting'), (75, 90, 'Phone: previous version restored. hawkBit shows the failure')],
  actions=['Use the release built with the fault flag. If it is not available, show the recording or the slide of the real rollback on 30 November and say so.'],
  voice='Use case six: automatic rollback. Now we install an update that we know will fail. The owner agrees and restarts the vehicle, as before. The vehicle boots into the new slot, and the health check starts. This time a part does not start properly, so the check fails. The vehicle does not stay on the broken system. It marks the new slot as bad and starts the old system again, by itself. The phone says: your previous version was restored. And hawkBit shows the failed update. This happened for real on the thirtieth of November, when a leftover file stopped the data broker. This time we did it on purpose, so you can see it.',
  comm='Same path as the OS update. The health check fails, the boot switch returns to the old slot, and the update agent reports "rolled back" to hawkBit and to the app.'),
 dict(id='8', title='Use case 7: remote deployment', secs=60, kind='usecase',
  panels=dict(dash='Fleet console: a second vehicle appears', jetson='Jetson: nothing changes on the hub', phone='Owner app or console on the phone', pov='The second computer on the other network'),
  beats=[(0, 15, 'Second machine, other network: start the VM'), (15, 45, 'Console: the second vehicle appears. Show its data'), (45, 60, 'Say what is the same and what differs')],
  actions=['Put the second computer on a different network (for example a different hotspot).'],
  voice='Use case seven: remote deployment. Here is a second computer, on a different network. It runs the same Leda image. We start it. It connects out to the same public address on our Jetson, and it appears in the fleet console as a second vehicle. We did not change anything on the Jetson. Telemetry, diagnostics and updates work the same way as for the first vehicle. Only the vehicle identity is different.',
  comm='The second vehicle has its own vehicle id, MQTT user and update token, added with the provisioning script. It uses the same outbound MQTT connection.'),
 dict(id='9', title='Use case 8: AI health and assistant', secs=90, kind='usecase',
  panels=dict(dash='Local cockpit: the vehicle running', jetson='Jetson terminal: assistant and local model running', phone='Owner app: Health summary, Ask tab', pov='The phone in hand: typing in the Ask tab'),
  beats=[(0, 25, 'Phone: Health banner and the AI summary label'), (25, 60, 'Ask tab: type Hi, then Is my vehicle okay?'), (60, 90, 'Jetson: the assistant and the model running. Say read-only')],
  actions=['Warm the assistant before recording: ask one question first, because the first answer after idle can take about a minute.'],
  voice='Use case eight: the AI health report and assistant. On the phone, the Health screen explains the state of the vehicle in plain words. A label says whether the summary was written by the AI or is a basic one. Fixed rules decide the status, so the AI cannot invent a problem. In the Ask tab, we can talk to the assistant. [Type Hi.] It answers warmly. [Type: Is my vehicle okay?] It looks up the facts and answers in simple words, and every answer is labelled: AI-generated, can be wrong. The assistant can only read. It cannot control the vehicle. It runs on the Jetson, with a local model, so the vehicle data does not leave the hub. [Show the Jetson with the assistant running.]',
  comm='App to hub API (account and vehicle checked), one-time ticket, assistant service, read-only lookups, local model, answer checked, phone.'),
 dict(id='10', title='Conclusion', secs=60, kind='slides',
  panels=None,
  beats=[(0, 30, 'Slides: results in numbers, then the known gaps'), (30, 60, 'Slide: conclusion, then say thank you')],
  actions=['Screen recording of the slides plus your voice, or you on camera.'],
  voice='To conclude: we built a software-defined vehicle platform from open-source Eclipse projects, and we showed it on a real skateboard. Seven use cases are verified, plus the AI assistant. The data goes from the skateboard to a phone over the internet only. Updates are safe: the owner agrees first, and a bad update undoes itself. We also know what is not finished: the delay we measured on the real CAN bus, the physical failure tests, and three Eclipse projects that we only evaluated. We learned that standard signals, containers and A/B updates make a vehicle much easier to update safely than one-off scripts. Thank you for watching.',
  comm='Repeat the chain in one sentence: skateboard, Leda, KUKSA, hub, phone, over the internet only.'),
 dict(id='11', title='End', secs=15, kind='slides',
  panels=None,
  beats=[(0, 15, 'End card: project name, university, partner, names')],
  actions=['Use the "Thank you" slide or a title card with the team names.'],
  voice='Thank you. KLE Tech University industry project.',
  comm=''),
]

PANELS = [('dash', 'Dashboard', 'laptop screen'), ('jetson', 'Jetson', 'hub screen'), ('phone', 'Phone', 'screen recording'), ('pov', 'Driver POV', 'camera')]


def fmt(s):
    return f'{s // 60}:{s % 60:02d}'


TOTAL = sum(s['secs'] for s in SCENES)
if __name__ == '__main__':
    print('total', fmt(TOTAL))
    for s in SCENES:
        assert s['beats'][-1][1] == s['secs'], s['id']
        print(s['id'], s['title'], fmt(s['secs']), len(s['voice'].split()), 'words')
