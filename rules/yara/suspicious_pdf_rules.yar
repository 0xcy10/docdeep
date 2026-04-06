rule DocDeep_PDF_ActiveContent_Indicators {
    meta:
        description = "Detects suspicious PDF active content markers"
        author = "DocDeep"
        category = "document"
    strings:
        $js = "/JavaScript" nocase
        $open = "/OpenAction" nocase
        $launch = "/Launch" nocase
        $embed = "/EmbeddedFile" nocase
    condition:
        uint32(0) == 0x25504446 and 2 of ($js, $open, $launch, $embed)
}
