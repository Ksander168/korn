from google import genai

client = genai.Client(api_key="AIzaSyDOot8MoH03vlnDH1CSiSvJA7YpfD_nxm4")

print("Gemini AI Test (type exit to stop)\n")

while True:
    user = input("You: ")

    if user.lower() == "exit":
        break

    response = client.models.generate_content(
        model="gemini-1.5-flash",
        contents=user
    )

    print("AI:", response.text)