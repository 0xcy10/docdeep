rule DocDeep_Office_Macro_Downloader_Hints {
    meta:
        description = "Detects suspicious macro downloader style keywords"
        author = "DocDeep"
        category = "document"
    strings:
        $a = "AutoOpen" nocase
        $b = "CreateObject" nocase
        $c = "WScript.Shell" nocase
        $d = "powershell" nocase
        $e = "MSXML2.XMLHTTP" nocase
    condition:
        3 of them
}
