-- 从 Summery.key（或指定 .key）按从左到右、从上到下跨页读取图片原名，
-- 再从 .key 包内 Data/ 取出原图像素，另存为「画稿/1.png、2.png…」。
-- 不改写源 .key，不导出为 PDF/PPT。
--
-- 用法：
--   osascript extract_keynote_images.applescript "/path/to/workdir"
--   osascript extract_keynote_images.applescript "/path/to/Summery.key" "/path/to/画稿"
--   osascript extract_keynote_images.applescript "/path/key" "/path/画稿" "/path/工具目录"

on run argv
	set argc to count of argv
	if argc is greater than or equal to 2 then
		set toolDir to ""
		set indexSpec to ""
		if argc is greater than or equal to 3 then
			set toolDir to item 3 of argv as text
		end if
		if argc is greater than or equal to 4 then
			set indexSpec to item 4 of argv as text
		end if
		return extractWithPaths(item 1 of argv as text, item 2 of argv as text, toolDir, indexSpec)
	else if argc is greater than or equal to 1 then
		return extractInFolder(item 1 of argv as text)
	else
		error "请传入工作目录，或传入：.key 文件路径、画稿文件夹路径。"
	end if
end run

on extractInFolder(workDir)
	set workDir to trimTrailingSlash(workDir)
	set docDir to workDir & "/Doc"
	set keyPath to docDir & "/Summery.key"
	set outDir to docDir & "/画稿"
	return extractWithPaths(keyPath, outDir, workDir, "")
end extractInFolder

on extractWithPaths(keyPath, outDir, toolDir, indexSpec)
	set keyPath to trimTrailingSlash(keyPath)
	set outDir to trimTrailingSlash(outDir)
	set toolDir to trimTrailingSlash(toolDir)
	
	do shell script "test -f " & quoted form of keyPath
	
	-- 优先用传入的工具目录，其次 Doc 上一级（应用目录），再试 .key / 画稿同级
	set pyHelper to ""
	set candidates to {}
	if toolDir is not "" then
		set end of candidates to toolDir & "/extract_from_keynote_zip.py"
	end if
	set end of candidates to parentDirectoryOf(parentDirectoryOf(keyPath)) & "/extract_from_keynote_zip.py"
	set end of candidates to parentDirectoryOf(keyPath) & "/extract_from_keynote_zip.py"
	set end of candidates to parentDirectoryOf(outDir) & "/extract_from_keynote_zip.py"
	repeat with c in candidates
		set cText to c as text
		try
			do shell script "test -f " & quoted form of cText
			set pyHelper to cText
			exit repeat
		end try
	end repeat
	if pyHelper is "" then
		error "找不到 extract_from_keynote_zip.py，请确认工具文件完整。"
	end if
	
	do shell script "mkdir -p " & quoted form of outDir
	
	set orderPath to "/tmp/keynote_extract_order.txt"
	
	tell application "Keynote"
		activate
		
		-- 若已打开同一文件，先关掉，避免冲突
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
		
		set nameList to {}
		repeat with pageNum from 1 to (count of slides of theDoc)
			set theSlide to slide pageNum of theDoc
			set metaList to {}
			set imgCount to count of images of theSlide
			repeat with i from 1 to imgCount
				set img to image i of theSlide
				set p to position of img
				set w to width of img as number
				set h to height of img as number
				-- 按幻灯片所见画面中心排序（非左上角、非原图像素中心）
				set cx to (item 1 of p as number) + w / 2
				set cy to (item 2 of p as number) + h / 2
				set end of metaList to {cx, cy, i}
			end repeat
			set metaList to my sortMetaByReadingOrder(metaList)
			
			repeat with slot from 1 to (count of metaList)
				set imgIndex to item 3 of item slot of metaList
				set img to image imgIndex of theSlide
				try
					set fn to file name of img as text
				on error
					error "第 " & pageNum & " 页第 " & imgIndex & " 张图无法读取原文件名。"
				end try
				if fn is "" then
					error "第 " & pageNum & " 页第 " & imgIndex & " 张图原文件名为空。"
				end if
				set end of nameList to fn
			end repeat
		end repeat
		
		-- 只读打开，不保存，不改写源文件
		close theDoc saving no
	end tell
	
	set nameCount to count of nameList
	if nameCount is 0 then
		error "文档中没有找到可提取的图片。"
	end if
	
	set textContent to ""
	repeat with n in nameList
		set textContent to textContent & (n as text) & linefeed
	end repeat
	do shell script "printf %s " & quoted form of textContent & " > " & quoted form of orderPath
	
	set pyCmd to "/usr/bin/python3 " & quoted form of pyHelper & " " & quoted form of keyPath & " " & quoted form of orderPath & " " & quoted form of outDir
	if indexSpec is not "" then
		set pyCmd to pyCmd & " " & quoted form of indexSpec
	end if
	set resultText to do shell script pyCmd
	return resultText & "（阅读顺序共 " & nameCount & " 张）"
end extractWithPaths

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
