-- Keynote 分镜替换 — 选择界面
-- 用法：osascript 选择界面.applescript "/path/to/app/dir"

on run argv
	if (count of argv) < 1 then error "请传入程序所在文件夹路径。"
	set appDir to trimTrailingSlash(item 1 of argv as text)
	set scriptPath to appDir & "/replace_keynote_images.applescript"
	
	set docDir to appDir & "/Doc"
	set templatePath to docDir & "/模版.key"
	set pngDir to docDir & "/PNG"
	set descPath to ""
	
	try
		do shell script "test -f " & quoted form of templatePath
	on error
		set templatePath to "(未选择)"
	end try
	try
		do shell script "test -d " & quoted form of pngDir
	on error
		set pngDir to "(未选择)"
	end try
	
	repeat with cand in {docDir & "/分镜描述.rtf", docDir & "/分镜描述.txt", docDir & "/分镜描述.text", docDir & "/分镜描述.md"}
		set c to cand as text
		try
			do shell script "test -f " & quoted form of c
			set descPath to c
			exit repeat
		end try
	end repeat
	if descPath is "" then set descPath to "(未选择)"
	
	repeat
		set summary to "请点击选择下面的项目（可反复修改），选好后点「开始替换」。" & return & return & ¬
			"① 模版文件：" & return & templatePath & return & return & ¬
			"② PNG 文件夹：" & return & pngDir & return & return & ¬
			"③ 分镜描述文件：" & return & descPath
		
		set choice to choose from list {¬
			"① 选择模版文件…", ¬
			"② 选择 PNG 文件夹…", ¬
			"③ 选择分镜描述文件…", ¬
			"▶︎ 开始替换", ¬
			"退出"} ¬
			with title "Keynote 分镜替换" with prompt summary ¬
			OK button name "确定" cancel button name "退出" without multiple selections allowed and empty selection allowed
		
		if choice is false then return "已退出"
		set itemChoice to item 1 of choice
		
		if itemChoice is "① 选择模版文件…" then
			try
				set f to choose file with prompt "选择 Keynote 模版文件（.key）" without invisibles
				set templatePath to POSIX path of f
				if templatePath ends with "/" then set templatePath to text 1 thru -2 of templatePath
			end try
			
		else if itemChoice is "② 选择 PNG 文件夹…" then
			try
				set f to choose folder with prompt "选择 PNG 文件夹"
				set pngDir to POSIX path of f
				if pngDir ends with "/" then set pngDir to text 1 thru -2 of pngDir
			end try
			
		else if itemChoice is "③ 选择分镜描述文件…" then
			try
				set f to choose file with prompt "选择分镜描述文件（.rtf / .txt）" without invisibles
				set descPath to POSIX path of f
				if descPath ends with "/" then set descPath to text 1 thru -2 of descPath
			end try
			
		else if itemChoice is "▶︎ 开始替换" then
			if templatePath is "(未选择)" or pngDir is "(未选择)" or descPath is "(未选择)" then
				display dialog "请先选择模版、PNG 文件夹和分镜描述文件。" buttons {"好"} default button 1 with icon caution
			else
				try
					do shell script "test -f " & quoted form of templatePath
					do shell script "test -d " & quoted form of pngDir
					do shell script "test -f " & quoted form of descPath
					do shell script "test -f " & quoted form of scriptPath
				on error errMsg
					display dialog "路径无效：" & errMsg buttons {"好"} default button 1 with icon stop
					return "路径无效"
				end try
				
				set userCancelled to false
				try
					display dialog "即将开始替换，可能需要几分钟。请不要手动关闭 Keynote。" buttons {"取消", "继续"} default button "继续" cancel button "取消"
				on error
					set userCancelled to true
				end try
				
				if userCancelled is false then
					try
						with timeout of 1800 seconds
							set resultText to do shell script "osascript " & quoted form of scriptPath & " " & quoted form of templatePath & " " & quoted form of pngDir & " " & quoted form of descPath & " " & quoted form of appDir
						end timeout
						display dialog resultText buttons {"好"} default button 1 with icon note
						return resultText
					on error errMsg number errNum
						display dialog "替换失败：" & return & errMsg & return & return & "若提示权限，请到「系统设置 → 隐私与安全性 → 自动化」允许控制 Keynote。" buttons {"好"} default button 1 with icon stop
						return "失败：" & errMsg
					end try
				end if
			end if
			
		else if itemChoice is "退出" then
			return "已退出"
		end if
	end repeat
end run

on trimTrailingSlash(posixPath)
	if posixPath ends with "/" and (length of posixPath) > 1 then
		return text 1 thru -2 of posixPath
	end if
	return posixPath
end trimTrailingSlash
