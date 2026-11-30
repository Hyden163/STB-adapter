-- 从分镜 Keynote 按从左到右、从上到下跨页读取文本框，
-- 镜头号保留 2、2A、32_1 这种写法，写成「2A. 描述」（不改写源 .key）。
--
-- 用法：
--   osascript extract_keynote_descriptions.applescript "/path/to/Summery.key" "/path/to/提取分镜描述.rtf"
-- 输出默认与 .key 放在同一目录。

on run argv
	if (count of argv) > 0 and (item 1 of argv as text) is "--parse" then
		if (count of argv) < 2 then error "请传入要解析的文本。"
		set parts to extractShotParts(item 2 of argv as text)
		if parts is missing value then return "MISSING"
		return (item 1 of parts as text) & tab & (item 2 of parts as text)
	end if
	if (count of argv) < 2 then
		error "请传入：.key 文件路径、输出 .rtf 路径。"
	end if
	return extractDescriptions(item 1 of argv as text, item 2 of argv as text)
end run

on extractDescriptions(keyPath, outRtfPath)
	set keyPath to trimTrailingSlash(keyPath)
	set outRtfPath to trimTrailingSlash(outRtfPath)
	
	do shell script "test -f " & quoted form of keyPath
	
	set descLabelList to {}
	set descList to {}
	
	tell application "Keynote"
		activate
		
		set docsToClose to {}
		repeat with d in documents
			try
				set docPath to path of d
				if docPath is keyPath then
					set end of docsToClose to d
				end if
			end try
		end repeat
		repeat with d in docsToClose
			try
				close d saving no
			end try
		end repeat
		
		open ((POSIX file keyPath) as alias)
		set opened to false
		repeat with waitI from 1 to 60
			delay 0.5
			if (count of documents) > 0 then
				set opened to true
				exit repeat
			end if
		end repeat
		if opened is false then
			error "无法打开 Keynote 文件：" & keyPath
		end if
		
		set theDoc to front document
		if (count of slides of theDoc) < 1 then
			error "文档没有任何幻灯片。"
		end if
		
		repeat with pageNum from 1 to (count of slides of theDoc)
			set theSlide to slide pageNum of theDoc
			set metaList to {}
			set shapeCount to count of shapes of theSlide
			repeat with i from 1 to shapeCount
				set sh to shape i of theSlide
				set p to position of sh
				set end of metaList to {item 1 of p as number, item 2 of p as number, i}
			end repeat
			set metaList to my sortMetaByReadingOrder(metaList)
			
			repeat with slot from 1 to (count of metaList)
				set shapeIndex to item 3 of item slot of metaList
				set sh to shape shapeIndex of theSlide
				try
					set shapeContent to object text of sh as text
				on error
					set shapeContent to ""
				end try
				set parts to my extractShotParts(shapeContent)
				if parts is not missing value then
					set end of descLabelList to item 1 of parts
					set end of descList to item 2 of parts
				end if
			end repeat
		end repeat
		
		close theDoc saving no
	end tell
	
	set descCount to count of descList
	if descCount is 0 then
		error "文档中没有找到含 Shot 序号的文本框。"
	end if
	
	set tmpTxt to "/tmp/keynote_sorter_extract_desc.txt"
	set tmpRtf to "/tmp/keynote_sorter_extract_desc.rtf"
	
	set textContent to ""
	repeat with i from 1 to descCount
		set labelText to item i of descLabelList as text
		set bodyText to item i of descList as text
		if bodyText is "" then
			set textContent to textContent & labelText & "." & linefeed
		else
			set textContent to textContent & labelText & ". " & bodyText & linefeed
		end if
	end repeat
	do shell script "printf %s " & quoted form of textContent & " > " & quoted form of tmpTxt
	do shell script "textutil -convert rtf -output " & quoted form of tmpRtf & " " & quoted form of tmpTxt
	
	set outDir to parentDirectoryOf(outRtfPath)
	do shell script "mkdir -p " & quoted form of outDir
	do shell script "mv -f " & quoted form of tmpRtf & " " & quoted form of outRtfPath
	
	return "完成：已提取 " & descCount & " 条分镜描述 → " & outRtfPath
end extractDescriptions

-- 读出 Shot 后的镜头号（2、2A、32_1）和冒号后的描述。找不到则 missing value。
on extractShotParts(shapeContent)
	set shapeContent to shapeContent as text
	set shotPos to offset of "Shot" in shapeContent
	if shotPos is 0 then return missing value
	
	set afterShotStart to shotPos + 4
	set contentLen to length of shapeContent
	if afterShotStart > contentLen then return missing value
	
	set i to afterShotStart
	repeat while i ≤ contentLen
		set c to character i of shapeContent
		if c is not space and c is not tab then exit repeat
		set i to i + 1
	end repeat
	if i > contentLen then return missing value
	
	set digitStart to i
	set digitEnd to i - 1
	repeat while i ≤ contentLen
		set c to character i of shapeContent
		if my isDigit(c) then
			set digitEnd to i
			set i to i + 1
		else
			exit repeat
		end if
	end repeat
	if digitEnd < digitStart then return missing value
	
	set labelText to text digitStart thru digitEnd of shapeContent
	if i ≤ contentLen and (character i of shapeContent) is "_" then
		set j to i + 1
		set subEnd to i
		set sawDigit to false
		repeat while j ≤ contentLen
			set c to character j of shapeContent
			if my isDigit(c) then
				set sawDigit to true
				set subEnd to j
				set j to j + 1
			else
				exit repeat
			end if
		end repeat
		if sawDigit then
			set labelText to labelText & (text i thru subEnd of shapeContent)
			set i to j
		end if
	else if i ≤ contentLen and my isLetter(character i of shapeContent) then
		set letterStart to i
		repeat while i ≤ contentLen
			set c to character i of shapeContent
			if my isLetter(c) then
				set i to i + 1
			else
				exit repeat
			end if
		end repeat
		set labelText to labelText & (text letterStart thru (i - 1) of shapeContent)
	else
		set j to i
		repeat while j ≤ contentLen
			set c to character j of shapeContent
			if c is space or c is tab then
				set j to j + 1
			else
				exit repeat
			end if
		end repeat
		if j ≤ contentLen and my isLetter(character j of shapeContent) then
			set letterStart to j
			set k to j
			repeat while k ≤ contentLen
				set c to character k of shapeContent
				if my isLetter(c) then
					set k to k + 1
				else
					exit repeat
				end if
			end repeat
			set m to k
			repeat while m ≤ contentLen
				set c to character m of shapeContent
				if c is space or c is tab then
					set m to m + 1
				else
					exit repeat
				end if
			end repeat
			if m ≤ contentLen and ((character m of shapeContent) is ":" or (character m of shapeContent) is "：") then
				set labelText to labelText & (text letterStart thru (k - 1) of shapeContent)
				set i to k
			end if
		end if
	end if
	
	repeat while i ≤ contentLen
		set c to character i of shapeContent
		if c is space or c is tab or c is ":" or c is "：" then
			set i to i + 1
		else
			exit repeat
		end if
	end repeat
	
	set bodyText to ""
	if i ≤ contentLen then set bodyText to text i thru contentLen of shapeContent
	return {labelText, bodyText}
end extractShotParts

on isDigit(c)
	return c is in {"0", "1", "2", "3", "4", "5", "6", "7", "8", "9"}
end isDigit

on isLetter(c)
	return c is in {"A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "P", "Q", "R", "S", "T", "U", "V", "W", "X", "Y", "Z", "a", "b", "c", "d", "e", "f", "g", "h", "i", "j", "k", "l", "m", "n", "o", "p", "q", "r", "s", "t", "u", "v", "w", "x", "y", "z"}
end isLetter

on sortMetaByReadingOrder(metaList)
	-- 同行 Y 容差 40pt：容差内视为同一行，按从左到右
	set n to count of metaList
	if n < 2 then return metaList
	set rowTol to 40
	repeat with passNum from 1 to (n - 1)
		repeat with j from 1 to (n - passNum)
			set a to item j of metaList
			set b to item (j + 1) of metaList
			set ay to item 2 of a as number
			set yB to item 2 of b as number
			set ax to item 1 of a as number
			set bx to item 1 of b as number
			set dy to ay - yB
			if dy < 0 then set dy to -dy
			set shouldSwap to false
			if dy ≤ rowTol then
				if ax > bx then set shouldSwap to true
			else if ay > yB then
				set shouldSwap to true
			end if
			if shouldSwap then
				set item j of metaList to b
				set item (j + 1) of metaList to a
			end if
		end repeat
	end repeat
	return metaList
end sortMetaByReadingOrder

on parentDirectoryOf(posixPath)
	set posixPath to trimTrailingSlash(posixPath)
	set oldDelims to AppleScript's text item delimiters
	set AppleScript's text item delimiters to "/"
	set parts to text items of posixPath
	if (count of parts) < 2 then
		set AppleScript's text item delimiters to oldDelims
		return "/"
	end if
	set parentParts to items 1 thru -2 of parts
	set parentPath to parentParts as text
	set AppleScript's text item delimiters to oldDelims
	if parentPath is "" then return "/"
	return parentPath
end parentDirectoryOf

on trimTrailingSlash(posixPath)
	if posixPath ends with "/" and (length of posixPath) > 1 then
		return text 1 thru -2 of posixPath
	end if
	return posixPath
end trimTrailingSlash
