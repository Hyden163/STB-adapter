-- 按阅读顺序（左→右、上→下，跨页累计）把源 Keynote 的画稿（顶层图片 + 合成群组，含边框）
-- 粘贴到目标 Keynote 对应序号的格子里：保留源图与边框，位置/尺寸用目标格子。
-- 结果另存为「分镜_已粘贴.key」，不改写源文件与原目标文件。
--
-- 用法：
--   osascript paste_keynote_images.applescript "/path/源.key" "/path/目标.key"
--   osascript paste_keynote_images.applescript "/path/源.key" "/path/目标.key" "/path/输出.key"

on run argv
	set argc to count of argv
	if argc is less than 2 then
		error "请传入：源.key、目标.key（可选第三项：输出.key）。"
	end if
	set sourcePath to item 1 of argv as text
	set targetPath to item 2 of argv as text
	if argc is greater than or equal to 3 then
		set outputPath to item 3 of argv as text
	else
		set outputPath to parentDirectoryOf(targetPath) & "/分镜_已粘贴.key"
	end if
	return pasteWithPaths(sourcePath, targetPath, outputPath)
end run

on pasteWithPaths(sourcePath, targetPath, outputPath)
	set sourcePath to trimTrailingSlash(sourcePath)
	set targetPath to trimTrailingSlash(targetPath)
	set outputPath to trimTrailingSlash(outputPath)
	
	do shell script "test -f " & quoted form of sourcePath
	do shell script "test -f " & quoted form of targetPath
	
	if sourcePath is equal to targetPath then
		error "源文件与目标文件不能是同一个。"
	end if
	if sourcePath is equal to outputPath then
		error "输出路径不能覆盖源文件。"
	end if
	
	-- 先复制目标为输出文件，再只打开副本
	do shell script "rm -f " & quoted form of outputPath & " && cp -f " & quoted form of targetPath & " " & quoted form of outputPath
	
	set sourceSizeBefore to do shell script "stat -f %z " & quoted form of sourcePath
	set targetSizeBefore to do shell script "stat -f %z " & quoted form of targetPath
	
	set pastedCount to 0
	set sourceCount to 0
	set targetCount to 0
	
	tell application "Keynote"
		activate
		
		-- 关掉可能冲突的已打开文档（按 Keynote 文档名匹配，通常不含 .key）
		set closeNames to {my documentNameOf(sourcePath), my documentNameOf(targetPath), my documentNameOf(outputPath)}
		set docsToClose to {}
		repeat with d in documents
			try
				set docName to name of d as text
				repeat with wantName in closeNames
					if docName is (wantName as text) then
						set end of docsToClose to d
						exit repeat
					end if
				end repeat
			end try
		end repeat
		repeat with d in docsToClose
			try
				close d saving no
			end try
		end repeat
		
		delay 0.5
		
		open ((POSIX file sourcePath) as alias)
		my waitFrontDocument()
		set srcDoc to front document
		set srcName to name of srcDoc as text
		
		open ((POSIX file outputPath) as alias)
		my waitFrontDocument()
		set outDoc to front document
		set outNameWanted to my documentNameOf(outputPath)
		set srcNameWanted to my documentNameOf(sourcePath)
		
		-- 若 front 不是输出文件，按文档名在已打开文档里找
		if (name of outDoc as text) is not equal to outNameWanted then
			set foundOut to missing value
			set foundSrc to missing value
			repeat with d in documents
				try
					set docName to name of d as text
					if docName is outNameWanted then set foundOut to d
					if docName is srcNameWanted or docName is srcName then set foundSrc to d
				end try
			end repeat
			if foundOut is not missing value then set outDoc to foundOut
			if foundSrc is not missing value then set srcDoc to foundSrc
		end if
		
		if (name of outDoc as text) is not equal to outNameWanted then
			error "无法打开输出文件：" & outputPath
		end if
		if srcDoc is outDoc then
			error "打开后源与输出指向同一文档，请关闭 Keynote 中已打开的相关文件后重试。"
		end if
		
		if (count of slides of srcDoc) < 1 then error "源文件没有任何幻灯片。"
		if (count of slides of outDoc) < 1 then error "目标文件没有任何幻灯片。"
		
		set srcSlots to my collectOrderedImageSlots(srcDoc)
		set tgtSlots to my collectOrderedImageSlots(outDoc)
		set sourceCount to count of srcSlots
		set targetCount to count of tgtSlots
		
		if sourceCount is 0 then error "源文件中没有找到可粘贴的图片。"
		if targetCount is 0 then error "目标文件中没有可替换的图片格子。"
		
		set pairCount to sourceCount
		if targetCount < pairCount then set pairCount to targetCount
		
		-- 从前到后：先拷贝粘贴成功，再删旧格；新对象严格套进目标格子位置/大小
		-- 源/目标格子均可为顶层图片或合成群组（群组整组拷贝）
		repeat with pairI from 1 to pairCount
			set srcMeta to item pairI of srcSlots
			set tgtMeta to item pairI of tgtSlots
			
			set srcPage to item 1 of srcMeta
			set srcKind to item 2 of srcMeta as text
			set srcIdx to item 3 of srcMeta
			set tgtPage to item 1 of tgtMeta
			set oldX to item 4 of tgtMeta
			set oldY to item 5 of tgtMeta
			set oldW to item 6 of tgtMeta
			set oldH to item 7 of tgtMeta
			
			-- 每次重新取 slide，避免引用过期；属性一律写全路径（防 Keynote 串到前台文档）
			-- 先赋给变量再传给 handler，避免 my foo(slide … of …, …) 解析失败
			set srcSlide to slide srcPage of srcDoc
			set tgtSlide to slide tgtPage of outDoc
			set tgtImg to my findSlotItemNearPosition(tgtSlide, oldX, oldY, oldW, oldH)
			try
				set pNow to position of tgtImg
				set oldX to item 1 of pNow as number
				set oldY to item 2 of pNow as number
				set oldW to width of tgtImg as number
				set oldH to height of tgtImg as number
			end try
			
			-- 1) 切到源窗口 → 选中源图/群组 → 拷贝
			my raiseKeynoteWindow(srcNameWanted)
			if srcKind is "group" then
				set selection of srcDoc to (group srcIdx of srcSlide)
			else
				set selection of srcDoc to (image srcIdx of srcSlide)
			end if
			delay 0.2
			my menuCopy()
			delay 0.25
			
			-- 2) 切到目标窗口 → 选中目标页 → 粘贴（先不删旧格）
			my raiseKeynoteWindow(outNameWanted)
			set selection of outDoc to tgtSlide
			delay 0.2
			set imgBefore to count of images of tgtSlide
			set grpBefore to 0
			try
				set grpBefore to count of groups of tgtSlide
			end try
			my menuPaste()
			delay 0.55
			
			set pasteInfo to my detectPastedItem(tgtSlide, imgBefore, grpBefore)
			if pasteInfo is missing value then
				my menuPaste()
				delay 0.7
				set pasteInfo to my detectPastedItem(tgtSlide, imgBefore, grpBefore)
			end if
			if pasteInfo is missing value then
				set imgAfter to count of images of tgtSlide
				set grpAfter to 0
				try
					set grpAfter to count of groups of tgtSlide
				end try
				error "第 " & pairI & " 张转换失败：目标第 " & tgtPage & " 页图片 " & imgBefore & "→" & imgAfter & "、群组 " & grpBefore & "→" & grpAfter & "（应为图片或群组 +1）。请确认已允许「辅助功能」控制 Keynote，并关掉多余 Keynote 窗口后重试。"
			end if
			
			-- 新对象：图片取末张，或群组取末组；先套进目标格子，再删旧格
			set newKind to item 1 of pasteInfo as text
			if newKind is "group" then
				set newImg to group (item 2 of pasteInfo) of tgtSlide
			else
				set newImg to image (item 2 of pasteInfo) of tgtSlide
			end if
			my fitImageToTargetSlot(newImg, oldX, oldY, oldW, oldH)
			
			try
				delete tgtImg
			on error
				my deleteOtherSlotNearSlot(tgtSlide, newImg, oldX, oldY, oldW, oldH)
			end try
			delay 0.08
			-- 删除后可能被微调：再强制套一次目标位置与大小
			try
				my fitImageToTargetSlot(newImg, oldX, oldY, oldW, oldH)
			on error
				set newImg to my findSlotItemNearPosition(tgtSlide, oldX, oldY, oldW, oldH)
				my fitImageToTargetSlot(newImg, oldX, oldY, oldW, oldH)
			end try
			
			set pastedCount to pastedCount + 1
		end repeat
		
		save outDoc
		delay 0.8
		close outDoc saving no
		close srcDoc saving no
	end tell
	
	-- 确认源与原目标未被改写
	set sourceSizeAfter to do shell script "stat -f %z " & quoted form of sourcePath
	set targetSizeAfter to do shell script "stat -f %z " & quoted form of targetPath
	if sourceSizeAfter is not equal to sourceSizeBefore then
		error "源文件在运行中被改动了（不应发生）。请检查 Keynote 是否自动保存了源文件。"
	end if
	if targetSizeAfter is not equal to targetSizeBefore then
		error "原目标文件在运行中被改动了（不应发生）。请检查 Keynote 是否自动保存了目标文件。"
	end if
	
	return "完成：已转换 " & pastedCount & " 张（源 " & sourceCount & " 张，目标 " & targetCount & " 张）。结果：" & outputPath
end pasteWithPaths

on menuCopy()
	tell application "Keynote" to activate
	tell application "System Events"
		tell process "Keynote"
			set frontmost to true
			try
				click menu item "拷贝" of menu "编辑" of menu bar 1
			on error
				click menu item "Copy" of menu "Edit" of menu bar 1
			end try
		end tell
	end tell
end menuCopy

on menuPaste()
	tell application "Keynote" to activate
	tell application "System Events"
		tell process "Keynote"
			set frontmost to true
			try
				click menu item "粘贴" of menu "编辑" of menu bar 1
			on error
				click menu item "Paste" of menu "Edit" of menu bar 1
			end try
		end tell
	end tell
end menuPaste

-- 把指定文档名的 Keynote 窗口提到最前（菜单拷贝/粘贴依赖前台窗口）
on raiseKeynoteWindow(docName)
	tell application "Keynote" to activate
	delay 0.08
	tell application "System Events"
		tell process "Keynote"
			set frontmost to true
			-- 优先用「窗口」菜单切换文档（比 AXRaise 更稳）
			try
				click menu item docName of menu "窗口" of menu bar 1
				delay 0.15
				return
			end try
			try
				click menu item docName of menu "Window" of menu bar 1
				delay 0.15
				return
			end try
			set wins to windows
			repeat with w in wins
				try
					set wName to name of w as text
					if wName is docName or wName starts with docName then
						perform action "AXRaise" of w
						delay 0.12
						return
					end if
				end try
			end repeat
			repeat with w in wins
				try
					set wName to name of w as text
					if wName contains docName then
						perform action "AXRaise" of w
						delay 0.12
						return
					end if
				end try
			end repeat
		end tell
	end tell
end raiseKeynoteWindow

on waitFrontDocument()
	tell application "Keynote"
		repeat with waitI from 1 to 60
			delay 0.5
			if (count of documents) > 0 then return
		end repeat
		error "无法打开 Keynote 文件。"
	end tell
end waitFrontDocument

-- 返回 {{pageNum, kind, idx, x, y, w, h}, ...} 跨页阅读顺序
-- kind 为 "image" 或 "group"；群组按整格画稿计入，与顶层图片一起排序
on collectOrderedImageSlots(theDoc)
	set slots to {}
	tell application "Keynote"
		repeat with pageNum from 1 to (count of slides of theDoc)
			set theSlide to slide pageNum of theDoc
			set metaList to {}
			set imgCount to count of images of theSlide
			repeat with i from 1 to imgCount
				set img to image i of theSlide
				set p to position of img
				set w to width of img as number
				set h to height of img as number
				set cx to (item 1 of p as number) + w / 2
				set cy to (item 2 of p as number) + h / 2
				set end of metaList to {cx, cy, "image", i, (item 1 of p as number), (item 2 of p as number), w, h}
			end repeat
			set groupCount to 0
			try
				set groupCount to count of groups of theSlide
			end try
			repeat with gi from 1 to groupCount
				set g to group gi of theSlide
				set p to position of g
				set w to width of g as number
				set h to height of g as number
				set cx to (item 1 of p as number) + w / 2
				set cy to (item 2 of p as number) + h / 2
				set end of metaList to {cx, cy, "group", gi, (item 1 of p as number), (item 2 of p as number), w, h}
			end repeat
			set metaList to my sortMetaByReadingOrder(metaList)
			repeat with slot from 1 to (count of metaList)
				set m to item slot of metaList
				set end of slots to {pageNum, item 3 of m, item 4 of m, item 5 of m, item 6 of m, item 7 of m, item 8 of m}
			end repeat
		end repeat
	end tell
	return slots
end collectOrderedImageSlots

-- 粘贴后：图片或群组数量 +1 即视为成功；返回 {kind, index}，失败返回 missing value
on detectPastedItem(theSlide, imgBefore, grpBefore)
	tell application "Keynote"
		set imgAfter to count of images of theSlide
		set grpAfter to 0
		try
			set grpAfter to count of groups of theSlide
		end try
		if imgAfter is equal to (imgBefore + 1) then
			return {"image", imgAfter}
		end if
		if grpAfter is equal to (grpBefore + 1) then
			return {"group", grpAfter}
		end if
	end tell
	return missing value
end detectPastedItem

on fitImageToTargetSlot(theImg, slotX, slotY, slotW, slotH)
	-- 严格按目标格子复刻：位置 + 宽高（与板块三替换图同一套做法）
	tell application "Keynote"
		set position of theImg to {slotX, slotY}
		set height of theImg to slotH
		set width of theImg to slotW
		set position of theImg to {slotX, slotY}
		-- 若比例锁定导致尺寸没落到目标值，再写一次
		set newW to width of theImg as number
		set newH to height of theImg as number
		set dw to newW - slotW
		if dw < 0 then set dw to -dw
		set dh to newH - slotH
		if dh < 0 then set dh to -dh
		if (dw > 0.5) or (dh > 0.5) then
			set height of theImg to slotH
			set width of theImg to slotW
			set position of theImg to {slotX, slotY}
		end if
	end tell
end fitImageToTargetSlot

on deleteOtherSlotNearSlot(theSlide, keepImg, slotX, slotY, slotW, slotH)
	tell application "Keynote"
		set keepPos to position of keepImg
		set keepCX to (item 1 of keepPos as number) + (width of keepImg as number) / 2
		set keepCY to (item 2 of keepPos as number) + (height of keepImg as number) / 2
		set targetCX to slotX + slotW / 2
		set targetCY to slotY + slotH / 2
		set imgCount to count of images of theSlide
		repeat with i from imgCount to 1 by -1
			set img to image i of theSlide
			try
				set p to position of img
				set w to width of img as number
				set h to height of img as number
				set cx to (item 1 of p as number) + w / 2
				set cy to (item 2 of p as number) + h / 2
				set dx to cx - targetCX
				set dy to cy - targetCY
				set dist to dx * dx + dy * dy
				set dxk to cx - keepCX
				set dyk to cy - keepCY
				set distKeep to dxk * dxk + dyk * dyk
				-- 在格子附近、又不是刚贴上的那张
				if dist < 400 and distKeep > 1 then
					delete img
					return
				end if
			end try
		end repeat
		set groupCount to 0
		try
			set groupCount to count of groups of theSlide
		end try
		repeat with gi from groupCount to 1 by -1
			set g to group gi of theSlide
			try
				set p to position of g
				set w to width of g as number
				set h to height of g as number
				set cx to (item 1 of p as number) + w / 2
				set cy to (item 2 of p as number) + h / 2
				set dx to cx - targetCX
				set dy to cy - targetCY
				set dist to dx * dx + dy * dy
				set dxk to cx - keepCX
				set dyk to cy - keepCY
				set distKeep to dxk * dxk + dyk * dyk
				if dist < 400 and distKeep > 1 then
					delete g
					return
				end if
			end try
		end repeat
	end tell
end deleteOtherSlotNearSlot

on findSlotItemNearPosition(theSlide, oldX, oldY, oldW, oldH)
	tell application "Keynote"
		set imgCount to count of images of theSlide
		set groupCount to 0
		try
			set groupCount to count of groups of theSlide
		end try
		if (imgCount + groupCount) < 1 then error "目标页没有可替换的图片或群组。"
		set bestKind to "image"
		set bestIdx to 1
		set bestDist to 1.0E+9
		set targetCX to oldX + oldW / 2
		set targetCY to oldY + oldH / 2
		repeat with i from 1 to imgCount
			set img to image i of theSlide
			set p to position of img
			set w to width of img as number
			set h to height of img as number
			set cx to (item 1 of p as number) + w / 2
			set cy to (item 2 of p as number) + h / 2
			set dx to cx - targetCX
			set dy to cy - targetCY
			set dist to dx * dx + dy * dy
			if dist < bestDist then
				set bestDist to dist
				set bestKind to "image"
				set bestIdx to i
			end if
		end repeat
		repeat with gi from 1 to groupCount
			set g to group gi of theSlide
			set p to position of g
			set w to width of g as number
			set h to height of g as number
			set cx to (item 1 of p as number) + w / 2
			set cy to (item 2 of p as number) + h / 2
			set dx to cx - targetCX
			set dy to cy - targetCY
			set dist to dx * dx + dy * dy
			if dist < bestDist then
				set bestDist to dist
				set bestKind to "group"
				set bestIdx to gi
			end if
		end repeat
		if bestKind is "group" then
			return group bestIdx of theSlide
		end if
		return image bestIdx of theSlide
	end tell
end findSlotItemNearPosition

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

on fileNameOf(posixPath)
	set posixPath to trimTrailingSlash(posixPath)
	set oldDelims to AppleScript's text item delimiters
	set AppleScript's text item delimiters to "/"
	set parts to text items of posixPath
	set n to count of parts
	if n < 1 then
		set AppleScript's text item delimiters to oldDelims
		return posixPath
	end if
	set theName to item n of parts as text
	set AppleScript's text item delimiters to oldDelims
	return theName
end fileNameOf

-- Keynote 窗口标题通常不含 .key 后缀
on documentNameOf(posixPath)
	set theName to fileNameOf(posixPath)
	if theName ends with ".key" then
		return text 1 thru -5 of theName
	end if
	if theName ends with ".KEY" then
		return text 1 thru -5 of theName
	end if
	return theName
end documentNameOf

on trimTrailingSlash(posixPath)
	if posixPath ends with "/" and (length of posixPath) > 1 then
		return text 1 thru -2 of posixPath
	end if
	return posixPath
end trimTrailingSlash
