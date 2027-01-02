# dsh-cua-industry-sop

[简体中文](README.md) | [English](README-en.md) | [繁體中文](README-zh-TW.md) | [日本語](README-ja.md) | [한국어](README-ko.md) | **हिन्दी** | [Español](README-es.md) | [Português](README-pt.md) | [Français](README-fr.md) | [Deutsch](README-de.md) | [Русский](README-ru.md)

**DeepSeek Harness (DSH 0.3/0.4.x)** के लिए केवल-पठन उद्योग CUA (Computer-Use Agent) SOP बंडल और स्किल पैकेज: `bank-statement-export`, `invoice-reconciliation-export` और `legacy-erp-report-export` हेतु G0–G3 मानव स्वीकृति गेट, चेकपॉइंट तथा दोहरे SHA-256 रेडैक्टेड साक्ष्य सत्यापन के साथ (वर्तमान में `draft` / `not-field-validated` सिंथेटिक ड्राई-रन स्थिति)।

## इंस्टॉलेशन

```bash
dsh plugin --profile <profile> add dsh-cua-industry-sop
```

- **संगतता**: DeepSeek Harness `>=0.3.0-rc.4 <0.4.0-0 || >=0.4.0-alpha.1 <0.5.0-0` (`0.4.0-rc.1` और `0.4.1-alpha.1` डिफ़ॉल्ट PTC मोड सहित), Node.js `^24.22.3 || >=26.13.1`, शून्य npm रनटाइम निर्भरता।
- **लोडिंग नोट**: Cordis bundle के माध्यम से DSH Chat सत्र में `cua-industry-sop` स्किल पंजीकृत करता है; अलग से इंस्टॉल करने के लिए `python3 install_skill.py` चलाएं।

## घटक और कमांड

यह केवल-स्किल SOP पैकेज है (कोई अलग Web UI नहीं) जो निम्नलिखित घटक और ऑफ़लाइन सत्यापन कमांड प्रदान करता है:

| घटक | एंट्रीपॉइंट | उद्देश्य |
| --- | --- | --- |
| DSH स्किल प्रदाता | `lib/index.js` / `cordis.patch.yml` | Cordis bundle द्वारा Chat सत्र में `cua-industry-sop` स्किल पंजीकृत करता है। |
| ऑफ़लाइन ड्राई-रन सिम्युलेटर | `npm run dry-run` (`python3 sim/dry_run.py --all`) | सिंथेटिक वातावरण में तीनों 14-चरणीय केवल-पठन SOP का अभ्यास। |
| स्कीमा व साक्ष्य सत्यापक | `npm run validate` (`python3 validate.py --all`) | JSON Schema 2020-12 से SOP और दोहरे SHA-256 साक्ष्य की जांच। |
| पूर्ण सत्यापन सूट | `npm run verify` | `dry_run.py`, `validate.py`, `pytest` और Node परीक्षण क्रमशः चलाता है। |
| स्किल इंस्टॉलर | `npm run install-skill` (`python3 install_skill.py`) | `skill/` को स्थानीय DSH स्किल निर्देशिका में इंस्टॉल करता है। |

## सामान्य उपयोग

1. **SOP और स्वीकृति गेट देखें**: `Standard` सत्र में `cua-industry-sop` लोड कर तीनों SOP व G0–G3 `approve_once` गेट की समीक्षा करें।
2. **ऑफ़लाइन सिंथेटिक सत्यापन**: `pnpm run verify` (या `pnpm run check`) चलाकर सभी ड्राई-रन और परीक्षण सत्यापित करें।
3. **ऑन-साइट पायलट सत्यापन**: वास्तविक उपयोग से पहले macOS/Windows मशीन पर [PILOT.md](PILOT.md) के अनुसार ऑन-साइट सत्यापन पूरा करें।

## कॉन्फ़िगरेशन

`cordis.patch.yml` द्वारा माउंट होता है और किसी अतिरिक्त कॉन्फ़िगरेशन कुंजी की आवश्यकता नहीं है। विवरण के लिए [docs/configuration.md](docs/configuration.md) देखें।

## सुरक्षा और गोपनीयता

- **स्थिति घोषणा (`draft` / `not-field-validated`)**: केवल ऑफ़लाइन सिंथेटिक ड्राई-रन और स्वचालित परीक्षण पूर्ण हैं; यह किसी वास्तविक बैंक या ERP से नहीं जुड़ता और मानव स्वीकृति का विकल्प नहीं है।
- **Fail-Closed गेट और रेडैक्टेड साक्ष्य**: सभी G0–G3 गेट एकल स्वीकृति लागू करते हैं और किसी भी लेखन प्रॉम्प्ट पर तुरंत प्रक्रिया रोकते हैं। विवरण [MARKET-VERIFICATION.md](MARKET-VERIFICATION.md) में देखें।

## दस्तावेज़ और लाइसेंस

- चीनी मार्केट विवरण: [docs/MARKET-zh.md](docs/MARKET-zh.md) · अंग्रेज़ी मार्केट विवरण: [docs/MARKET-en.md](docs/MARKET-en.md)
- पायलट गाइड: [PILOT.md](PILOT.md) · सत्यापन रिकॉर्ड: [MARKET-VERIFICATION.md](MARKET-VERIFICATION.md)
- स्क्रीनशॉट योजना: [docs/SCREENSHOT-STORYBOARD.md](docs/SCREENSHOT-STORYBOARD.md)
- लाइसेंस: Apache-2.0 (विवरण के लिए [LICENSE](LICENSE) देखें)
