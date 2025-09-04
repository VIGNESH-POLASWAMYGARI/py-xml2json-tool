from lxml import etree
import re
from pathlib import Path
import json

class XMLPreprocessor:
    def __init__(self, filepath: Path, xsdfolder: Path = Path('42')):
        self.filepath = filepath
        self.xml_root = None
        if self.is_valid_xml():
            print(f"XML file found: {self.filepath}")
            xml_text = self.xml_preprocess()
            xml_text = self.path_replace(xml_text)
            if xml_text:
                self.xml_root = self.parse_xml(xml_text)
                self.validate_schema(self.xml_root, xsdfolder)
        else:
            print("Not a valid XML file")

    def is_valid_xml(self):
        return (
            self.filepath.exists()
            and self.filepath.is_file()
            and self.filepath.suffix.lower() == ".xml"
        )

    def xml_preprocess(self):
        xml_text = self.filepath.read_text(encoding='utf-8')
        entities = json.loads(Path("entities.json").read_text(encoding="utf-8"))
        found_entities = set(re.findall(r'&(\w+);', xml_text))
        
        replaced = False
        for entity in found_entities:
            if entity in entities:
                replacement = f"&#{entities[entity]};"
                xml_text = xml_text.replace(f"&{entity};", replacement)
                replaced = True

        print("Entities replaced" if replaced else "No entities found")
        return xml_text

    def path_replace(self, text):
        pattern = r'SYSTEM\s+"([^"]+)"'
        return re.sub(pattern, lambda m: f'SYSTEM "{Path(m.group(1)).as_posix()}"', text)

    def parse_xml(self, text):
        parser = etree.XMLParser(remove_comments=True, remove_blank_text=True)
        try:
            root = etree.fromstring(text.encode("utf-8"), parser)
            print("XML parsed successfully")
            return root
        except etree.XMLSyntaxError as e:
            raise SyntaxError(f"XML parsing failed: {e}")

    def __call__(self):
        if not self.xml_root:
            raise ValueError("XML root not initialized")
        print("Root attributes:", self.xml_root.attrib)
        return self.xml_root

    def validate_schema(self, xml_root: etree._Element, xsdfolder: Path):
        xsi_ns = xml_root.nsmap.get("xsi")
        if not xsi_ns:
            raise ValueError("XSI namespace not found in XML")

        # Try both schema location attributes
        schema_loc = (
            xml_root.attrib.get(f"{{{xsi_ns}}}noNamespaceSchemaLocation")
            or xml_root.attrib.get(f"{{{xsi_ns}}}schemaLocation")
        )
        if not schema_loc:
            raise ValueError("Schema location not found in XML")

        # If schemaLocation contains namespace + file pairs, take only the file path
        parts = schema_loc.split()
        schema_file = parts[-1] if len(parts) > 1 else parts[0]

        xsd_path = xsdfolder / Path(schema_file).name
        try:
            xsd_doc = etree.parse(str(xsd_path))
            schema = etree.XMLSchema(xsd_doc)
            schema.assertValid(xml_root)
            print("Schema validated successfully")
        except Exception as e:
            print("Schema validation failed:", e)
            raise SyntaxError("Schema validation failed")


class XMLToJSON:
    def convert(self, xml_root: etree._Element):
        result = {}
        self.add_attributes(xml_root, result)
        self.add_children(xml_root, result)
        return {str(xml_root.tag): result}

    def add_attributes(self, element, result):
        if element.attrib:
            result["@attributes"] = dict(element.attrib)

    def add_children(self, element, result):
        children = list(element)
        if children:
            for child in children:
                child_result = self.convert(child)
                tag, content = list(child_result.items())[0]
                if child.tail and child.tail.strip():
                    content["#tail"] = child.tail.strip()

                if tag in result:
                    result[tag] = result[tag] + [content] if isinstance(result[tag], list) else [result[tag], content]
                else:
                    result[tag] = content
        elif element.text and element.text.strip():
            result["#text"] = element.text.strip()

if __name__ == "__main__":
    try:
        filepath = Path(input("Enter XML file path: ").strip('"'))
        processor = XMLPreprocessor(filepath)
        xml_root = processor()
        converter = XMLToJSON()
        json_data = converter.convert(xml_root)

        Path('output.json').write_text(json.dumps(json_data, indent=4), encoding='utf-8')
        print(json_data)

    except Exception as e:
        print("Error:", e)
