-- 读取 PNG 文件夹内按序号命名的 .png（如 1.png、4A.png、4B.png），
-- 以及「分镜描述」中按编号列表的镜头文案；
-- 按模版每个槽位的 Shot 序号精确匹配：有对应文件或描述才替换，否则保持原样。
-- 文案替换模板中的 XXX，或 Shot N: 后面的已有正文（保留前缀与结尾句号样式），
-- 尽量保持原位置与尺寸，另存为 分镜_已替换.key（不覆盖模版）。
-- PNG 路径或分镜描述路径可为空：为空则跳过该部分，只替换已指定的部分（至少指定其一）。
-- 第 6 个参数为 sequential 时不看 Shot 序号：
--   有 PNG：按文件名顺序填图片槽，文案不改。
--   PNG 留空、只有分镜描述：按描述文件顺序填文字框，并把 Shot 编号改成该条描述的编号；图片不改。
-- 槽位都是从左到右、从上到下。缺省或 match 仍为精确匹配。
--
-- 用法：
--   osascript replace_keynote_images.applescript "/path/to/workdir"
--   osascript replace_keynote_images.applescript "/path/模版.key" "/path/PNG" "/path/分镜描述.rtf" "/path/工具目录"
--   osascript replace_keynote_images.applescript "/path/模版.key" "" "/path/分镜描述.rtf" "/path/工具目录"
--   osascript replace_keynote_images.applescript "/path/模版.key" "/path/PNG" "" "/path/工具目录" "/path/分镜_已替换.key" sequential
-- 或双击「开始替换.command」打开选择界面

property pngLabelList : {}
property pngBaseList : {}
property pngPathList : {}
property pngUsedList : {}
property descLabelList : {}
property descTextList : {}
property pngCursor : 0
property descCursor : 0

on run argv
	set argc to count of argv
	if argc is greater than or equal to 3 then
		set templatePath to item 1 of argv as text
		set pngDir to item 2 of argv as text
		set descPath to item 3 of argv as text
		set toolDir to ""
		if argc is greater than or equal to 4 then
			set toolDir to item 4 of argv as text
		end if
		if argc is greater than or equal to 5 then
			set outputPath to item 5 of argv as text
		else
			set outputPath to parentDirectoryOf(templatePath) & "/分镜_已替换.key"
		end if
		set insertMode to "match"
		if argc is greater than or equal to 6 then
			set insertMode to item 6 of argv as text
		end if
		if insertMode is not "match" and insertMode is not "sequential" then
			error "替换方式无效：" & insertMode
		end if
		return replaceWithPathsMode(templatePath, pngDir, descPath, outputPath, toolDir, insertMode)
	else if argc is greater than or equal to 1 then
		return replaceImagesInFolder(item 1 of argv as text)
	else
		error "请传入工作目录，或传入：模版.key、PNG文件夹、分镜描述文件 三个路径（后两者可为空）。"
	end if
end run

on replaceImagesInFolder(workDir)
	set workDir to trimTrailingSlash(workDir)
	set docDir to workDir & "/Doc"
	set templatePath to docDir & "/模版.key"
	set pngDir to docDir & "/PNG"
	set outputPath to docDir & "/分镜_已替换.key"
	set descPath to findDescriptionFile(docDir)
	return replaceWithPaths(templatePath, pngDir, descPath, outputPath, workDir)
end replaceImagesInFolder

on replaceWithPaths(templatePath, pngDir, descPath, outputPath, toolDir)
	return replaceWithPathsMode(templatePath, pngDir, descPath, outputPath, toolDir, "match")
end replaceWithPaths

on replaceWithPathsMode(templatePath, pngDir, descPath, outputPath, toolDir, insertMode)
	set templatePath to trimTrailingSlash(templatePath)
	set pngDir to trimTrailingSlash(pngDir)
	set descPath to trimTrailingSlash(descPath)
	set outputPath to trimTrailingSlash(outputPath)
	
	do shell script "test -f " & quoted form of templatePath
	
	set doPng to (pngDir is not "")
	set doDesc to (descPath is not "")
	if insertMode is "sequential" then
		if doPng then
			set doDesc to false
		end if
		if (doPng is false) and (doDesc is false) then
			error "顺序插入需要指定 PNG 文件夹或分镜描述文件。"
		end if
	else if (doPng is false) and (doDesc is false) then
		error "请至少指定 PNG 文件夹或分镜描述文件之一。"
	end if
	
	set pngLabelList to {}
	set pngBaseList to {}
	set pngPathList to {}
	set pngUsedList to {}
	set pngCursor to 0
	set descCursor to 0
	set pngIndexedCount to 0
	if doPng then
		do shell script "test -d " & quoted form of pngDir
		if insertMode is "sequential" then
			my buildPngSequence(pngDir)
			set pngIndexedCount to count of my pngPathList
			if pngIndexedCount is 0 then
				error "PNG 文件夹里没有 .png 图片。"
			end if
		else
			my buildPngIndex(pngDir)
			set pngIndexedCount to count of my pngLabelList
			if pngIndexedCount is 0 then
				error "未找到按序号命名的 PNG（如 1.png、4A.png）。"
			end if
		end if
	end if
	
	set descLabelList to {}
	set descTextList to {}
	set descIndexedCount to 0
	if doDesc then
		do shell script "test -f " & quoted form of descPath
		my loadDescriptions(descPath, toolDir)
		set descIndexedCount to count of my descLabelList
		if descIndexedCount is 0 then
			error "分镜描述文件中没有解析到镜头描述：" & descPath
		end if
	end if
	
	-- 先复制模版为输出文件，再只打开副本，避免 Keynote 改写原模版
	do shell script "rm -f " & quoted form of outputPath & " && cp -f " & quoted form of templatePath & " " & quoted form of outputPath
	
	set templateSizeBefore to do shell script "stat -f %z " & quoted form of templatePath
	
	set pngReplaced to 0
	set descReplaced to 0
	set slotTotal to 0
	set descSlotTotal to 0
	
	tell application "Keynote"
		activate
		
		set docsToClose to {}
		repeat with d in documents
			try
				set docPath to path of d
				if docPath is templatePath or docPath is outputPath then
					set end of docsToClose to d
				end if
			end try
		end repeat
		repeat with d in docsToClose
			try
				close d saving no
			end try
		end repeat
		
		open ((POSIX file outputPath) as alias)
		set opened to false
		repeat with waitI from 1 to 30
			delay 0.5
			if (count of documents) > 0 then
				set opened to true
				exit repeat
			end if
		end repeat
		if opened is false then
			error "无法打开输出文件：" & outputPath
		end if
		
		set theDoc to front document
		if (count of slides of theDoc) < 1 then
			error "模版没有任何幻灯片。"
		end if
		
		set imagesPerPage to count of images of slide 1 of theDoc
		set shapesPerPage to count of shapes of slide 1 of theDoc
		if doPng and imagesPerPage < 1 then
			error "模版第 1 页没有可替换的图片。"
		end if
		if doDesc and shapesPerPage < 1 then
			error "模版第 1 页没有可替换的文本框（shapes）。"
		end if
		
		set pageCount to count of slides of theDoc
		
		repeat with pageNum from 1 to pageCount
			set theSlide to slide pageNum of theDoc
			
			-- 本页文本框按阅读顺序排序（图片槽位与文本框按同序号配对）
			set shapeMetaList to {}
			set shapeCount to count of shapes of theSlide
			repeat with i from 1 to shapeCount
				set sh to shape i of theSlide
				set p to position of sh
				set end of shapeMetaList to {item 1 of p as number, item 2 of p as number, i}
			end repeat
			set shapeMetaList to my sortMetaByReadingOrder(shapeMetaList)
			
			-- ===== 替换图片（按配对文本框的 Shot 序号匹配 N.png）=====
			if doPng then
				set imgMetaList to {}
				set imgCount to count of images of theSlide
				repeat with i from 1 to imgCount
					set img to image i of theSlide
					set p to position of img
					set end of imgMetaList to {item 1 of p as number, item 2 of p as number, i}
				end repeat
				set imgMetaList to my sortMetaByReadingOrder(imgMetaList)
				
				set shapeSlotCount to count of shapeMetaList
				repeat with slot from 1 to (count of imgMetaList)
					set imgIndex to item 3 of item slot of imgMetaList
					set img to image imgIndex of theSlide
					set slotTotal to slotTotal + 1
					
					set pngPath to missing value
					if insertMode is "sequential" then
						set pngPath to my takeNextSequentialPng()
					else
						set shotLabel to missing value
						if slot ≤ shapeSlotCount then
							set shapeIndex to item 3 of item slot of shapeMetaList
							set sh to shape shapeIndex of theSlide
							set shotLabel to my getShotLabelFromShape(sh)
						end if
						if shotLabel is not missing value then
							set pngPath to my takePngForLabel(shotLabel)
						end if
					end if
					if pngPath is not missing value then
						set oldPos to position of img
						set oldW to width of img
						set oldH to height of img
						
						set file name of img to POSIX file pngPath
						
						set position of img to oldPos
						set newW to width of img
						set newH to height of img
						if (newW is not oldW) or (newH is not oldH) then
							set height of img to oldH
							set width of img to oldW
							set position of img to oldPos
						end if
						
						set pngReplaced to pngReplaced + 1
					end if
				end repeat
			end if
			
			-- ===== 替换文本框（按 Shot 序号匹配 N. 描述行）=====
			if doDesc then
				repeat with slot from 1 to (count of shapeMetaList)
					set shapeIndex to item 3 of item slot of shapeMetaList
					set sh to shape shapeIndex of theSlide
					
					set newDesc to missing value
					set shotLabel to my getShotLabelFromShape(sh)
					if shotLabel is not missing value then
						if insertMode is "sequential" then
							set descSlotTotal to descSlotTotal + 1
							set descPair to my takeNextSequentialDesc()
							if descPair is not missing value then
								set newLabel to item 1 of descPair
								set newDesc to item 2 of descPair
							end if
						else
							set newDesc to my lookupDescForLabel(shotLabel)
						end if
					end if
					if newDesc is not missing value then
						set oldPos to position of sh
						set oldW to width of sh
						set oldH to height of sh
						
						if insertMode is "sequential" then
							set didLabel to my replaceShapeShotLabelKeepingStyle(sh, newLabel)
							if didLabel is false then error "文本框中未能替换 Shot 编号。"
						end if
						my replaceShapeXxxKeepingStyle(sh, newDesc)
						
						set position of sh to oldPos
						set width of sh to oldW
						set height of sh to oldH
						
						set descReplaced to descReplaced + 1
					end if
				end repeat
			end if
		end repeat
		
		try
			save theDoc
		end try
		delay 1
		try
			close theDoc saving yes
		on error
			close theDoc saving no
		end try
	end tell
	
	set templateSizeAfter to do shell script "stat -f %z " & quoted form of templatePath
	if templateSizeBefore is not templateSizeAfter then
		error "模版.key 在运行中被改动了（不应发生）。请检查 Keynote 是否自动保存了模版。"
	end if
	
	if insertMode is "sequential" then
		if doPng then
			set pngTotal to count of my pngPathList
			return "完成：按文件名顺序插入了 " & (pngReplaced as text) & " 张图片（文件夹共 " & (pngTotal as text) & " 张，模版图片槽 " & (slotTotal as text) & " 个），从左到右、从上到下。没填到的槽保持原图，文案未改。已另存为 " & outputPath
		end if
		set descTotal to count of my descTextList
		return "完成：按描述顺序插入了 " & (descReplaced as text) & " 条文案（描述共 " & (descTotal as text) & " 条，模版文字槽 " & (descSlotTotal as text) & " 个），从左到右、从上到下。Shot 编号已改成对应描述的编号。没填到的文字保持原文，图片未改。已另存为 " & outputPath
	end if
	
	set pngNote to pngReplaced as text
	if doPng is false then set pngNote to "跳过"
	set descNote to descReplaced as text
	if doDesc is false then set descNote to "跳过"
	return "完成：替换了 " & pngNote & " 张图片、" & descNote & " 条文案，共 " & pageCount & " 页，已另存为 " & outputPath
end replaceWithPathsMode

-- 顺序插入：文件夹内全部 PNG，按文件名自然顺序（1、2、10）
on buildPngSequence(pngDir)
	set pngPathList to {}
	set pngCursor to 0
	set pngNames to listPngFilesSorted(pngDir)
	repeat with nm in pngNames
		set nmText to nm as text
		if nmText is not "" then
			set end of pngPathList to (pngDir & "/" & nmText)
		end if
	end repeat
end buildPngSequence

on takeNextSequentialPng()
	if pngCursor ≥ (count of my pngPathList) then return missing value
	set pngCursor to pngCursor + 1
	return item pngCursor of my pngPathList
end takeNextSequentialPng

on takeNextSequentialDesc()
	if descCursor ≥ (count of my descTextList) then return missing value
	set descCursor to descCursor + 1
	return {item descCursor of my descLabelList, item descCursor of my descTextList}
end takeNextSequentialDesc

-- 扫描 PNG 文件夹，建立标签→路径索引（支持 1.png、4A.png、4B.png 等）
on buildPngIndex(pngDir)
	set pngLabelList to {}
	set pngBaseList to {}
	set pngPathList to {}
	set pngUsedList to {}
	set pngNames to listPngFilesSorted(pngDir)
	repeat with nm in pngNames
		set nmText to nm as text
		set stem to my pngStemLabel(nmText)
		if stem is not "" then
			set baseNum to my pngBaseNumber(stem)
			if baseNum > 0 then
				set end of pngLabelList to stem
				set end of pngBaseList to baseNum
				set end of pngPathList to (pngDir & "/" & nmText)
				set end of pngUsedList to false
			end if
		end if
	end repeat
end buildPngIndex

-- 文件名 stem：纯数字或数字+字母（如 4、4A、4B）
on pngStemLabel(fileName)
	set fileName to fileName as text
	if fileName ends with ".png" or fileName ends with ".PNG" then
		set stem to text 1 thru -5 of fileName
	else
		set stem to fileName
	end if
	if (count of stem) is 0 then return ""
	set c to character 1 of stem
	if c is not in {"0", "1", "2", "3", "4", "5", "6", "7", "8", "9"} then return ""
	set seenLetter to false
	repeat with i from 1 to (count of stem)
		set c to character i of stem
		if c is in {"0", "1", "2", "3", "4", "5", "6", "7", "8", "9"} then
			if seenLetter then return ""
		else if c is in {"A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "P", "Q", "R", "S", "T", "U", "V", "W", "X", "Y", "Z", "a", "b", "c", "d", "e", "f", "g", "h", "i", "j", "k", "l", "m", "n", "o", "p", "q", "r", "s", "t", "u", "v", "w", "x", "y", "z"} then
			set seenLetter to true
		else
			return ""
		end if
	end repeat
	return stem
end pngStemLabel

on pngBaseNumber(stemLabel)
	set digits to ""
	repeat with i from 1 to (count of stemLabel)
		set c to character i of stemLabel
		if c is in {"0", "1", "2", "3", "4", "5", "6", "7", "8", "9"} then
			set digits to digits & c
		else
			exit repeat
		end if
	end repeat
	if digits is "" then return 0
	try
		return digits as integer
	on error
		return 0
	end try
end pngBaseNumber

-- 取与 Shot 标签精确匹配的未用 PNG（如 Shot 4A → 4A.png）
on takePngForLabel(shotLabel)
	set want to my normalizeLabel(shotLabel)
	repeat with i from 1 to (count of my pngLabelList)
		if (my normalizeLabel(item i of my pngLabelList) is want) and (item i of my pngUsedList is false) then
			set item i of my pngUsedList to true
			return item i of my pngPathList
		end if
	end repeat
	return missing value
end takePngForLabel

on lookupDescForLabel(shotLabel)
	set want to my normalizeLabel(shotLabel)
	repeat with i from 1 to (count of my descLabelList)
		if my normalizeLabel(item i of my descLabelList) is want then
			return item i of my descTextList
		end if
	end repeat
	return missing value
end lookupDescForLabel

on normalizeLabel(t)
	set t to t as text
	set out to ""
	repeat with i from 1 to (count of t)
		set c to character i of t
		if c ≥ "a" and c ≤ "z" then
			set out to out & (ASCII character ((ASCII number c) - 32))
		else
			set out to out & c
		end if
	end repeat
	return out
end normalizeLabel

-- 从文本框读取 Shot 后的标签（如 4、4A、4B）；找不到则 missing value
on getShotLabelFromShape(sh)
	tell application "Keynote"
		set shapeContent to object text of sh as text
	end tell
	set rangeInfo to findShotLabelRange(shapeContent)
	if rangeInfo is missing value then return missing value
	set labelStart to item 1 of rangeInfo
	set labelEnd to item 2 of rangeInfo
	set shapeContent to item 3 of rangeInfo
	return text labelStart thru labelEnd of shapeContent
end getShotLabelFromShape

-- 返回 {labelStart, labelEnd, shapeContent}；找不到则 missing value
on findShotLabelRange(shapeContent)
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
	
	set labelStart to i
	set labelEnd to i - 1
	repeat while i ≤ contentLen
		set c to character i of shapeContent
		if c is in {"0", "1", "2", "3", "4", "5", "6", "7", "8", "9"} then
			set labelEnd to i
			set i to i + 1
		else
			exit repeat
		end if
	end repeat
	repeat while i ≤ contentLen
		set c to character i of shapeContent
		if c is in {"A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "P", "Q", "R", "S", "T", "U", "V", "W", "X", "Y", "Z", "a", "b", "c", "d", "e", "f", "g", "h", "i", "j", "k", "l", "m", "n", "o", "p", "q", "r", "s", "t", "u", "v", "w", "x", "y", "z"} then
			set labelEnd to i
			set i to i + 1
		else
			exit repeat
		end if
	end repeat
	if labelEnd < labelStart then return missing value
	return {labelStart, labelEnd, shapeContent}
end findShotLabelRange

-- 只替换 Shot 后的编号（含 4A 这种字母），字体字号沿用原编号
on replaceShapeShotLabelKeepingStyle(sh, newLabel)
	tell application "Keynote"
		set shapeContent to object text of sh as text
	end tell
	set rangeInfo to findShotLabelRange(shapeContent)
	if rangeInfo is missing value then return false
	
	set labelStart to item 1 of rangeInfo
	set labelEnd to item 2 of rangeInfo
	set shapeContent to item 3 of rangeInfo
	set newLabelText to newLabel as text
	set newLabelLen to length of newLabelText
	set prefixLen to labelStart - 1
	set oldSuffixStart to labelEnd + 1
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
		
		set labelFont to item labelStart of savedFonts as text
		set labelSize to item labelStart of savedSizes as real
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
	set newContent to prefix & newLabelText & suffix
	set newLen to length of newContent
	set newLabelEnd to prefixLen + newLabelLen
	
	tell application "Keynote"
		set object text of sh to newContent
		tell object text of sh
			repeat with i from 1 to prefixLen
				set font of character i to (item i of savedFonts as text)
				set size of character i to (item i of savedSizes as real)
			end repeat
			repeat with i from (prefixLen + 1) to newLabelEnd
				set font of character i to labelFont
				set size of character i to labelSize
			end repeat
			set suffixIdx to 0
			repeat with i from (newLabelEnd + 1) to newLen
				set suffixIdx to suffixIdx + 1
				set oldI to oldSuffixStart + suffixIdx - 1
				set font of character i to (item oldI of savedFonts as text)
				set size of character i to (item oldI of savedSizes as real)
			end repeat
		end tell
	end tell
	return true
end replaceShapeShotLabelKeepingStyle

-- 替换文案：有 XXX 则替换 XXX；否则替换 Shot N: 后面的正文（保留前缀与结尾句号样式）
on replaceShapeXxxKeepingStyle(sh, description)
	set cleaned to stripTrailingPeriod(description)
	
	tell application "Keynote"
		set shapeContent to object text of sh as text
		
		set savedFonts to {}
		set savedSizes to {}
		tell object text of sh
			set charCount to count of characters
			repeat with i from 1 to charCount
				copy (font of character i as text) to end of savedFonts
				copy (size of character i as real) to end of savedSizes
			end repeat
		end tell
		
		set xxxPos to offset of "XXX" in shapeContent
		if xxxPos > 0 then
			set descFont to item xxxPos of savedFonts
			set descSize to item xxxPos of savedSizes
			set prefixLen to xxxPos - 1
			set oldSuffixStart to xxxPos + 3
			set newContent to my fillXxxPlaceholder(shapeContent, cleaned)
		else
			set bodyInfo to my findShotBodyRange(shapeContent)
			if bodyInfo is missing value then
				error "文本框中未找到 Shot 序号或 XXX 占位符：" & shapeContent
			end if
			set bodyStart to item 1 of bodyInfo
			set bodyEnd to item 2 of bodyInfo
			set suffixStart to item 3 of bodyInfo
			set contentLen to length of shapeContent
			
			if bodyStart > contentLen then
				error "文本框中 Shot 后没有可替换的正文：" & shapeContent
			end if
			
			set descFont to item bodyStart of savedFonts
			set descSize to item bodyStart of savedSizes
			set prefixLen to bodyStart - 1
			set oldSuffixStart to bodyEnd + 1
			
			set prefixText to text 1 thru prefixLen of shapeContent
			set suffixText to ""
			if suffixStart ≤ contentLen then
				set suffixText to text suffixStart thru contentLen of shapeContent
			end if
			set newContent to prefixText & cleaned & suffixText
		end if
		
		set descLen to length of cleaned
		set newLen to length of newContent
		set descStart to prefixLen + 1
		set descEnd to prefixLen + descLen
		
		set object text of sh to newContent
		tell object text of sh
			repeat with i from 1 to prefixLen
				set font of character i to item i of savedFonts
				set size of character i to item i of savedSizes
			end repeat
			if descLen > 0 then
				set font of characters descStart thru descEnd to descFont
				set size of characters descStart thru descEnd to descSize
			end if
			set suffixIdx to 0
			repeat with i from (descEnd + 1) to newLen
				set suffixIdx to suffixIdx + 1
				set oldI to oldSuffixStart + suffixIdx - 1
				if oldI ≤ (count of savedFonts) then
					set font of character i to item oldI of savedFonts
					set size of character i to item oldI of savedSizes
				end if
			end repeat
		end tell
	end tell
end replaceShapeXxxKeepingStyle

-- 返回 {bodyStart, bodyEnd, suffixStart, shapeContent}；找不到 Shot 则 missing value
on findShotBodyRange(shapeContent)
	set shapeContent to shapeContent as text
	set rangeInfo to findShotLabelRange(shapeContent)
	if rangeInfo is missing value then return missing value
	
	set labelEnd to item 2 of rangeInfo
	set contentLen to length of shapeContent
	set i to labelEnd + 1
	
	repeat while i ≤ contentLen
		set c to character i of shapeContent
		if c is space or c is tab or c is ":" or c is "：" then
			set i to i + 1
		else
			exit repeat
		end if
	end repeat
	
	if i > contentLen then return missing value
	
	set bodyStart to i
	set bodyEnd to contentLen
	repeat while bodyEnd ≥ bodyStart
		set c to character bodyEnd of shapeContent
		if c is "。" or c is "." then
			set bodyEnd to bodyEnd - 1
		else
			exit repeat
		end if
	end repeat
	
	set suffixStart to bodyEnd + 1
	return {bodyStart, bodyEnd, suffixStart, shapeContent}
end findShotBodyRange

-- 只替换第一处 XXX；description 应为已去掉末尾句号的文本
on fillXxxPlaceholder(templateText, cleaned)
	set AppleScript's text item delimiters to "XXX"
	set parts to text items of templateText
	set AppleScript's text item delimiters to ""
	if (count of parts) < 2 then
		error "文本框中未找到占位符 XXX：" & templateText
	end if
	set filled to (item 1 of parts) & cleaned
	if (count of parts) > 2 then
		set AppleScript's text item delimiters to "XXX"
		set filled to filled & (items 2 thru -1 of parts as text)
		set AppleScript's text item delimiters to ""
	else
		set filled to filled & (item 2 of parts)
	end if
	return filled
end fillXxxPlaceholder

on stripTrailingPeriod(t)
	set t to t as text
	repeat while (t ends with "。") or (t ends with ".")
		set t to text 1 thru -2 of t
	end repeat
	return t
end stripTrailingPeriod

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

on findDescriptionFile(workDir)
	set candidates to {workDir & "/分镜描述.rtf", workDir & "/分镜描述.txt", workDir & "/分镜描述.text", workDir & "/分镜描述.md"}
	repeat with p in candidates
		set pText to p as text
		try
			do shell script "test -f " & quoted form of pText
			return pText
		end try
	end repeat
	error "找不到分镜描述文件（支持 分镜描述.rtf / .txt）。"
end findDescriptionFile

-- 解析编号列表，写入 descLabelList / descTextList（格式：标签\t文案）
on loadDescriptions(descPath, toolDir)
	set descLabelList to {}
	set descTextList to {}
	set tmpTxt to "/tmp/keynote_sorter_descriptions.txt"
	if descPath ends with ".rtf" or descPath ends with ".RTF" then
		do shell script "textutil -convert txt -output " & quoted form of tmpTxt & " " & quoted form of descPath
	else
		do shell script "cp -f " & quoted form of descPath & " " & quoted form of tmpTxt
	end if
	
	-- 优先用传入的工具目录（打包 .app 时描述文件在别的文件夹），再试描述文件附近
	set pyCandidates to {}
	if toolDir is not "" then
		set end of pyCandidates to trimTrailingSlash(toolDir) & "/parse_descriptions.py"
	end if
	set end of pyCandidates to parentDirectoryOf(parentDirectoryOf(descPath)) & "/parse_descriptions.py"
	set end of pyCandidates to parentDirectoryOf(descPath) & "/parse_descriptions.py"
	set pyScript to ""
	repeat with c in pyCandidates
		set cText to c as text
		try
			do shell script "test -f " & quoted form of cText
			set pyScript to cText
			exit repeat
		end try
	end repeat
	if pyScript is "" then
		error "找不到 parse_descriptions.py，请确认工具文件完整。"
	end if
	
	set outList to "/tmp/keynote_sorter_descriptions_lines.txt"
	do shell script "/usr/bin/python3 " & quoted form of pyScript & " " & quoted form of tmpTxt & " " & quoted form of outList
	
	set listing to do shell script "cat " & quoted form of outList
	if listing is "" then return
	repeat with ln in paragraphs of listing
		set lnText to ln as text
		if lnText is not "" then
			set tabPos to offset of tab in lnText
			if tabPos > 0 then
				set idxText to text 1 thru (tabPos - 1) of lnText
				set descText to text (tabPos + 1) thru -1 of lnText
				if idxText is not "" then
					set end of descLabelList to idxText
					set end of descTextList to descText
				end if
			end if
		end if
	end repeat
end loadDescriptions

on listPngFilesSorted(pngDir)
	set listing to do shell script "find " & quoted form of pngDir & " -maxdepth 1 -type f -iname '*.png' -exec basename {} \\; | sort -V"
	if listing is "" then return {}
	return paragraphs of listing
end listPngFilesSorted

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
