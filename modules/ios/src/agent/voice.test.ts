// The pairing that failed on the phone: the voice message's form, encoded the way `expo/fetch` encodes it before sending.
// On the phone `FormData` is React Native's with Expo's patch over it, not the Node one jest provides — built here the same way.
import { convertFormDataAsync } from "expo/build/winter/fetch/convertFormData";
import { recordingPart } from "./voice.ts";

const loaded = jest.requireActual<{ default?: typeof FormData } & typeof FormData>("react-native/Libraries/Network/FormData");
const PhoneFormData = loaded.default ?? loaded;
// Actual, not the stub jest-expo puts in its place.
jest.requireActual<{ installFormDataPatch: (formData: typeof FormData) => void }>("expo/build/winter/FormData").installFormDataPatch(PhoneFormData);

describe("a voice message's upload", () => {
  it("goes as a file part expo/fetch can encode: its name, its type and the recording's bytes", async () => {
    const form = new PhoneFormData();
    form.append("file", recordingPart("file:///cache/voice.m4a", async () => new Uint8Array([0x61, 0x61, 0x63])) as unknown as Blob);

    const { body, boundary } = await convertFormDataAsync(form, "b");

    expect(boundary).toBe("b");
    expect(new TextDecoder().decode(body)).toBe(
      '--b\r\ncontent-disposition: form-data; name="file"; filename="voice.m4a"\r\ncontent-type: audio/mp4\r\n\r\naac\r\n--b--\r\n',
    );
  });
});
