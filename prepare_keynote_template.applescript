-- 按分镜图片数量预备模版：统计第 1 页图片数，计算所需页数，
-- 先删到只留第 1 页再复制够用页数，并按从左到右、从上到下
-- 将文本框中「Shot」后的序号改为 1…N（超过 N 的格子不改）。
-- 改序号时保留前后文字内容与字体/字号；新序号沿用原数字的字体与字号。
-- 直接改写所选模版文件（不另存副本）。
--
-- 用法：
--   osascript prepare_keynote_template.applescript "/path/模版.key" 10

on run argv
	if (count of argv) < 2 then
		error "请传入：模版.key 路径、分镜图片数量。"
	end if
	set templatePath to item 1 of argv as text
	set shotCountText to item 2 of argv as text
	try
		set shotCount to shotCountText as integer
	on error
		error "分镜图片数量必须是正整数：" & shotCountText
	end try
	if shotCount < 1 then
		error "分镜图片数量必须 ≥ 1。"
	end if
	return prepareTemplate(templatePath, shotCount)
end run

on prepareTemplate(templatePath, shotCount)
	set templatePath to trimTrailingSlash(templatePath)
	do shell script "test -f " & quoted form of templatePath
	
	tell application "Keynote"
		activate
		
		set docsToClose to {}
		repeat with d in documents
			try
				set docPath to path of d
				if docPath is templatePath then
					set end of docsToClose to d
				end if
			end try
		end repeat
		repeat with d in docsToClose
			try
				close d saving no
			end try
		end repeat
		
		open ((POSIX file templatePath) as alias)
		set opened to false
		repeat with waitI from 1 to 30
			delay 0.5
			if (count of documents) > 0 then
				set opened to true
				exit repeat
			end if
		end repeat
		if opened is false then
			error "无法打开模版文件：" & templatePath
		end if
		
		set theDoc to front document
		if (count of slides of theDoc) < 1 then
			error "模版没有任何幻灯片。"
		end if
		
		set imagesPerPage to count of images of slide 1 of theDoc
		if imagesPerPage < 1 then
			error "模版第 1 页没有图片，无法计算页数。"
		end if
		
		set pagesNeeded to (shotCount + imagesPerPage - 1) div imagesPerPage
		
		-- 先只留第 1 页，再复制到所需页数
		repeat while (count of slides of theDoc) > 1
			delete slide (count of slides of theDoc) of theDoc
		end repeat
		repeat while (count of slides of theDoc) < pagesNeeded
			duplicate slide 1 of theDoc
		end repeat
		
		set shotIndex to 1
		repeat with pageNum from 1 to pagesNeeded
			if shotIndex > shotCount then exit repeat
			
			set theSlide to slide pageNum of theDoc
			set metaList to {}
			set shapeCount to count of shapes of theSlide
			repeat with i from 1 to shapeCount
				set sh to shape i of theSlide
				set p to position of sh
				set end of metaList to {item 1 of p as number, item 2 of p as number, i}
			end repeat
			set metaList to my sortMetaByReadingOrder(metaList)
			
			set n to count of metaList
			repeat with slot from 1 to n
				if shotIndex > shotCount then exit repeat
				
				set shapeIndex to item 3 of item slot of metaList
				set sh to shape shapeIndex of theSlide
				set didReplace to my replaceShapeShotNumberKeepingStyle(sh, shotIndex)
				if didReplace then
					set shotIndex to shotIndex + 1
				end if
			end repeat
		end repeat
		
		save theDoc
		delay 1
		close theDoc saving no
	end tell
	
	set numbered to shotIndex - 1
	return "完成：每页 " & imagesPerPage & " 张图，共 " & pagesNeeded & " 页，已将 Shot 编号为 1…" & numbered & "（已直接保存模版）。"
end prepareTemplate

-- 只替换「Shot」后第一段连续数字；保留前后文字原有字体/字号；新数字用原数字字体/字号。
-- 找不到 Shot 序号则返回 false。
on replaceShapeShotNumberKeepingStyle(sh, newNum)
	tell application "Keynote"
		set shapeContent to object text of sh as text
	end tell
	set rangeInfo to findShotDigitRange(shapeContent)
	if rangeInfo is missing value then return false
	
	set digitStart to item 1 of rangeInfo
	set digitEnd to item 2 of rangeInfo
	set shapeContent to item 3 of rangeInfo
	set newNumText to newNum as text
	set newDigitLen to length of newNumText
	set prefixLen to digitStart - 1
	set oldSuffixStart to digitEnd + 1
	set contentLen to length of shapeContent
	
	tell application "Keynote"
		set savedFonts to {}
		set savedSizes to {}
		tell object text of sh
			set charCount to count of characters
			repeat with i from 1 to charCount
				copy (font of character i as text) to end of savedFonts
				copy (size of character i as real) to end of savedSizes
			end repeat
		end tell
		
		set digitFont to item digitStart of savedFonts as text
		set digitSize to item digitStart of savedSizes as real
	end tell
	
	if prefixLen ≥ 1 then
		set prefix to text 1 thru prefixLen of shapeContent
	else
		set prefix to ""
	end if
	if oldSuffixStart > contentLen then
		set suffix to ""
	else
		set suffix to text oldSuffixStart thru -1 of shapeContent
	end if
	set newContent to prefix & newNumText & suffix
	set newLen to length of newContent
	set newDigitEnd to prefixLen + newDigitLen
	
	tell application "Keynote"
		set object text of sh to newContent
		tell object text of sh
			repeat with i from 1 to prefixLen
				set font of character i to (item i of savedFonts as text)
				set size of character i to (item i of savedSizes as real)
			end repeat
			repeat with i from (prefixLen + 1) to newDigitEnd
				set font of character i to digitFont
				set size of character i to digitSize
			end repeat
			set suffixIdx to 0
			repeat with i from (newDigitEnd + 1) to newLen
				set suffixIdx to suffixIdx + 1
				set oldI to oldSuffixStart + suffixIdx - 1
				set font of character i to (item oldI of savedFonts as text)
				set size of character i to (item oldI of savedSizes as real)
			end repeat
		end tell
	end tell
	return true
end replaceShapeShotNumberKeepingStyle

-- 返回 {digitStart, digitEnd, shapeContent}；找不到则 missing value
on findShotDigitRange(shapeContent)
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
	return {digitStart, digitEnd, shapeContent}
end findShotDigitRange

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

on trimTrailingSlash(posixPath)
	if posixPath ends with "/" and (length of posixPath) > 1 then
		return text 1 thru -2 of posixPath
	end if
	return posixPath
end trimTrailingSlash
