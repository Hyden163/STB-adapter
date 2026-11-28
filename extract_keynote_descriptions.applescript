-- 从分镜 Keynote 按从左到右、从上到下跨页读取文本框，
-- 去掉「Shot N:」/「Shot N：」前缀，保留后文（含标点），
-- 写成编号列表 RTF（不改写源 .key）。
--
-- 用法：
--   osascript extract_keynote_descriptions.applescript "/path/to/Summery.key" "/path/to/提取分镜描述.rtf"

on run argv
	if (count of argv) < 2 then
		error "请传入：.key 文件路径、输出 .rtf 路径。"
	end if
	return extractDescriptions(item 1 of argv as text, item 2 of argv as text)
end run

on extractDescriptions(keyPath, outRtfPath)
	set keyPath to trimTrailingSlash(keyPath)
	set outRtfPath to trimTrailingSlash(outRtfPath)
	
	do shell script "test -f " & quoted form of keyPath
	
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
				set bodyText to my extractShotBody(shapeContent)
				if bodyText is not missing value then
					set end of descList to bodyText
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
		set textContent to textContent & i & ". " & (item i of descList as text) & linefeed
	end repeat
	do shell script "printf %s " & quoted form of textContent & " > " & quoted form of tmpTxt
	do shell script "textutil -convert rtf -output " & quoted form of tmpRtf & " " & quoted form of tmpTxt
	
	set outDir to parentDirectoryOf(outRtfPath)
	do shell script "mkdir -p " & quoted form of outDir
	do shell script "mv -f " & quoted form of tmpRtf & " " & quoted form of outRtfPath
	
	return "完成：已提取 " & descCount & " 条分镜描述 → " & outRtfPath
end extractDescriptions

-- 找到 Shot + 数字后，跳过空白与 :/：，返回后文；找不到 Shot 序号则 missing value
on extractShotBody(shapeContent)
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
		if c is in {"0", "1", "2", "3", "4", "5", "6", "7", "8", "9"} then
			set digitEnd to i
			set i to i + 1
		else
			exit repeat
		end if
	end repeat
	if digitEnd < digitStart then return missing value
	
	-- 跳过数字后的空白与冒号
	set i to digitEnd + 1
	repeat while i ≤ contentLen
		set c to character i of shapeContent
		if c is space or c is tab or c is ":" or c is "：" then
			set i to i + 1
		else
			exit repeat
		end if
	end repeat
	
	if i > contentLen then return ""
	return text i thru contentLen of shapeContent
end extractShotBody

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
